import tkinter as tk
from tkinter import ttk
from datetime import datetime

class VirtualMessageList(tk.Frame):
    """
    Виртуальный список сообщений - отображает только видимые сообщения
    """
    
    def __init__(self, parent, ui_settings, main_window):
        super().__init__(parent, bg=ui_settings.colors['canvas'])
        
        self.ui_settings = ui_settings
        self.main_window = main_window
        self.client = None
        self.messages = []
        self.message_bubbles = {}
        self.bubble_positions = {}
        self.visible_range = (0, 0)
        self.container_height = 0
        self.item_height = 80
        self.update_scheduled = False
        self.height_cache = {}
        
        # Создаем холст с прокруткой
        self.canvas = tk.Canvas(self, bg=ui_settings.colors['canvas'],
                               highlightthickness=0)
        self.v_scrollbar = ttk.Scrollbar(self, orient="vertical", 
                                         command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.v_scrollbar.set)
        
        # Фрейм-контейнер для сообщений
        self.container = tk.Frame(self.canvas, bg=ui_settings.colors['canvas'])
        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.container, anchor="nw", 
            tags="container"
        )
        
        # Размещаем
        self.canvas.pack(side="left", fill="both", expand=True)
        self.v_scrollbar.pack(side="right", fill="y")
        
        # Привязки событий
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        
        # Обновляем ширину контейнера при изменении размера
        self.bind("<Configure>", self._on_widget_configure)
    
    def _on_canvas_configure(self, event):
        """При изменении размера холста"""
        self.canvas.itemconfig("container", width=event.width)
        self._schedule_update()
    
    def _on_widget_configure(self, event):
        """При изменении размера виджета"""
        self._schedule_update()
    
    def _on_mousewheel(self, event):
        """Обработка колесика мыши"""
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        self._schedule_update()
    
    def _schedule_update(self):
        """Планируем обновление"""
        if not self.update_scheduled:
            self.update_scheduled = True
            self.after(50, self._update_visible_range)
    
    def _update_visible_range(self):
        """Обновить видимый диапазон сообщений"""
        self.update_scheduled = False
        
        if not self.messages:
            return
        
        try:
            # Получаем видимую область
            canvas_height = self.canvas.winfo_height()
            if canvas_height <= 0:
                return
            
            top_y = self.canvas.canvasy(0)
            bottom_y = self.canvas.canvasy(canvas_height)
            
            # Находим видимые сообщения
            first_visible = None
            last_visible = None
            
            for i, (msg_id, y_pos) in self.bubble_positions.items():
                height = self.height_cache.get(msg_id, self.item_height)
                msg_bottom = y_pos + height
                
                if msg_bottom >= top_y and first_visible is None:
                    first_visible = i
                
                if y_pos <= bottom_y:
                    last_visible = i
            
            if first_visible is None:
                first_visible = 0
            if last_visible is None:
                last_visible = len(self.messages) - 1
            
            # Добавляем буфер
            buffer = 3
            first_visible = max(0, first_visible - buffer)
            last_visible = min(len(self.messages) - 1, last_visible + buffer)
            
            # Если диапазон не изменился - выходим
            if (first_visible, last_visible) == self.visible_range:
                return
            
            self.visible_range = (first_visible, last_visible)
            self._render_visible_range()
            
        except Exception as e:
            print(f"Ошибка в _update_visible_range: {e}")
    
    def _render_visible_range(self):
        """Отрендерить видимые сообщения"""
        try:
            # Определяем, какие сообщения должны быть видны
            needed_ids = set()
            for i in range(self.visible_range[0], self.visible_range[1] + 1):
                if i < len(self.messages):
                    msg = self.messages[i]
                    msg_id = msg.get('message_id', f"msg_{i}")
                    needed_ids.add(msg_id)
            
            # Удаляем невидимые
            to_remove = []
            for msg_id, bubble in self.message_bubbles.items():
                if msg_id not in needed_ids:
                    bubble.destroy()
                    to_remove.append(msg_id)
            
            for msg_id in to_remove:
                del self.message_bubbles[msg_id]
            
            # Создаем видимые
            for i in range(self.visible_range[0], self.visible_range[1] + 1):
                if i >= len(self.messages):
                    continue
                
                msg = self.messages[i]
                msg_id = msg.get('message_id', f"msg_{i}")
                
                if msg_id not in self.message_bubbles:
                    self._create_message_bubble(msg, i)
                else:
                    self._position_message_bubble(msg_id, i)
            
        except Exception as e:
            print(f"Ошибка в _render_visible_range: {e}")
    
    def _create_message_bubble(self, message, index):
        """Создать пузырек сообщения"""
        try:
            from client.ui.message_bubble import MessageBubble
            
            msg_type = message.get('type', 'text')
            
            # Системное сообщение
            if msg_type == 'system':
                # Создаем простую метку для системных сообщений
                from tkinter import ttk
                frame = ttk.Frame(self.container)
                label = ttk.Label(frame, text=message.get('message', ''), 
                                 foreground=self.ui_settings.colors['system'],
                                 font=self.ui_settings.small_font)
                label.pack()
                
                msg_id = message.get('message_id', f"sys_{index}")
                self.message_bubbles[msg_id] = frame
                self._position_message_bubble(msg_id, index)
                return
            
            # Обычное сообщение
            if self.client is None:
                print(f"⚠️ client не установлен, сообщение {index} не отображается")
                return
            
            is_own = message['from'] == self.client.username
            msg_id = message.get('message_id', f"msg_{index}")
            
            print(f"📨 Создаем пузырек {msg_id} для {message['from']}")
            
            bubble = MessageBubble(
                self.container,
                message,
                self.ui_settings,
                is_own=is_own,
                on_image_click=self.client.show_image if hasattr(self.client, 'show_image') else None,
                on_video_click=self.client.play_video if hasattr(self.client, 'play_video') else None,
                on_reaction_click=self.client.add_reaction if hasattr(self.client, 'add_reaction') else None,
                on_voice_play=self.client.play_voice_message if hasattr(self.client, 'play_voice_message') else None,
                on_audio_file_click=self.client.play_audio_file if hasattr(self.client, 'play_audio_file') else None,
                message_id=msg_id,
                status_manager=self.client.status_manager if is_own else None,
                current_username=self.client.username
            )
            
            self.message_bubbles[msg_id] = bubble
            self._position_message_bubble(msg_id, index)
            
            # Уточняем высоту
            def update_height():
                self.after(10, lambda: self._update_bubble_height(msg_id, index))
            
            self.after(10, update_height)
            
        except Exception as e:
            print(f"Ошибка создания пузырька {index}: {e}")
    
    def _position_message_bubble(self, msg_id, index):
        """Разместить пузырек"""
        if msg_id not in self.message_bubbles:
            return
        
        bubble = self.message_bubbles[msg_id]
        
        # Получаем позицию
        if index in self.bubble_positions:
            _, y_pos = self.bubble_positions[index]
        else:
            # Вычисляем позицию
            y_pos = 0
            for i in range(index):
                if i in self.bubble_positions:
                    prev_msg_id, prev_y = self.bubble_positions[i]
                    prev_height = self.height_cache.get(prev_msg_id, self.item_height)
                    y_pos = prev_y + prev_height + self.ui_settings.message_spacing
            
            self.bubble_positions[index] = (msg_id, y_pos)
        
        # Размещаем
        canvas_width = self.canvas.winfo_width()
        if canvas_width > 0:
            bubble.place(x=5, y=y_pos, width=canvas_width - 20)
    
    def _update_bubble_height(self, msg_id, index):
        """Уточнить высоту сообщения"""
        if msg_id not in self.message_bubbles:
            return
        
        bubble = self.message_bubbles[msg_id]
        real_height = bubble.winfo_height()
        
        if real_height > 0:
            self.height_cache[msg_id] = real_height
    
    def set_messages(self, messages, current_chat):
        """Установить список всех сообщений"""
        print(f"📚 VirtualMessageList.set_messages: {len(messages)} сообщений")
        
        self.messages = messages
        self.current_chat = current_chat
        
        # Очищаем всё
        self.message_bubbles.clear()
        self.bubble_positions.clear()
        self.height_cache.clear()
        
        for widget in self.container.winfo_children():
            widget.destroy()
        
        if not messages:
            self.canvas.configure(scrollregion=(0, 0, 0, 0))
            return
        
        # Вычисляем позиции
        y_pos = 0
        for i, msg in enumerate(messages):
            msg_id = msg.get('message_id', f"msg_{i}")
            self.bubble_positions[i] = (msg_id, y_pos)
            self.height_cache[msg_id] = self.item_height
            y_pos += self.item_height + self.ui_settings.message_spacing
        
        self.container_height = y_pos
        self.canvas.configure(scrollregion=(0, 0, 0, self.container_height))
        
        # Обновляем видимую область
        self._update_visible_range()
        
        # Прокручиваем вниз
        self.scroll_to_bottom()
    
    def add_new_message(self, message):
        """Добавить новое сообщение"""
        print(f"📨 VirtualMessageList.add_new_message: {message.get('message_id')}")
        
        self.messages.append(message)
        new_index = len(self.messages) - 1
        msg_id = message.get('message_id', f"msg_{new_index}")
        
        # Вычисляем позицию
        if new_index > 0 and (new_index - 1) in self.bubble_positions:
            prev_msg_id, prev_y = self.bubble_positions[new_index - 1]
            prev_height = self.height_cache.get(prev_msg_id, self.item_height)
            y_pos = prev_y + prev_height + self.ui_settings.message_spacing
        else:
            y_pos = 0
        
        self.bubble_positions[new_index] = (msg_id, y_pos)
        self.height_cache[msg_id] = self.item_height
        
        # Обновляем общую высоту
        self.container_height = y_pos + self.item_height
        self.canvas.configure(scrollregion=(0, 0, 0, self.container_height))
        
        # Если новое сообщение в видимой области, создаем его
        if new_index >= self.visible_range[0] and new_index <= self.visible_range[1]:
            self._create_message_bubble(message, new_index)
        
        # Прокручиваем вниз
        if self.ui_settings.auto_scroll:
            self.scroll_to_bottom()
    
    def clear(self):
        """Очистить список"""
        self.messages = []
        self.message_bubbles.clear()
        self.bubble_positions.clear()
        self.height_cache.clear()
        
        for widget in self.container.winfo_children():
            widget.destroy()
        
        self.canvas.configure(scrollregion=(0, 0, 0, 0))
    
    def scroll_to_bottom(self):
        """Прокрутить вниз"""
        self.canvas.yview_moveto(1.0)
        self._update_visible_range()
