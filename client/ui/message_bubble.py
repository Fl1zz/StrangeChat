import tkinter as tk
from tkinter import messagebox
import os
from client.messaging.message_status import MessageStatusWidget, MessageStatus
from client.ui.reaction_picker import ReactionPicker
from client.voice.voice_widget import VoiceMessageWidget
from client.voice.voice_player import VoiceMessagePlayer

class MessageBubble(tk.Frame):
    """Виджет сообщения в виде облачка"""
    
    def __init__(self, parent, message, ui_settings, is_own=True, 
                 on_image_click=None, on_video_click=None, 
                 on_reaction_click=None, on_voice_play=None,
                 on_audio_file_click=None,
                 message_id=None, status_manager=None, current_username=None):
        super().__init__(parent, bg=ui_settings.colors['canvas'])
        
        self.message = message
        self.ui_settings = ui_settings
        self.is_own = is_own
        self.on_image_click = on_image_click
        self.on_video_click = on_video_click
        self.on_reaction_click = on_reaction_click
        self.on_voice_play = on_voice_play
        self.on_audio_file_click = on_audio_file_click
        self.message_id = message_id or str(id(message))
        self.reactions = message.get('reactions', {})
        self.status_manager = status_manager
        self.current_username = current_username
        self.voice_player = None
        self.reaction_btn = None
        self.reaction_frames = []
        
        print(f"💬 Создание сообщения {self.message_id}, is_own={is_own}")
        print(f"👤 Текущий пользователь: {current_username}")
        print(f"👍 Реакции при создании: {self.reactions}")
        
        # Определяем цвета
        if is_own:
            bg_color = ui_settings.colors['message_bg_my']
            fg_color = ui_settings.colors['my_message']
            anchor = 'e' if ui_settings.message_align == 'right' else 'w'
        else:
            bg_color = ui_settings.colors['message_bg_their']
            fg_color = ui_settings.colors['their_message']
            anchor = 'w'
        
        # Создаем основную рамку сообщения
        self.bubble_frame = tk.Frame(self, bg=bg_color, relief='solid', bd=1)
        self.bubble_frame.pack(pady=2, padx=10, anchor=anchor, fill=tk.X)
        
        # Верхняя строка с отправителем и временем
        header_frame = tk.Frame(self.bubble_frame, bg=bg_color)
        header_frame.pack(fill=tk.X, padx=5, pady=(3, 0))
        
        sender = "Вы" if is_own else message['from']
        sender_label = tk.Label(header_frame, text=sender, 
                               font=ui_settings.bold_font,
                               fg=fg_color, bg=bg_color)
        sender_label.pack(side=tk.LEFT)
        
        if ui_settings.show_timestamps:
            timestamp = message.get('timestamp', '')
            time_str = timestamp.split('T')[1][:5] if 'T' in timestamp else ''
            time_label = tk.Label(header_frame, text=time_str,
                                 font=ui_settings.small_font,
                                 fg=ui_settings.colors['timestamp'],
                                 bg=bg_color)
            time_label.pack(side=tk.RIGHT, padx=5)
        
        # Содержимое сообщения
        content_frame = tk.Frame(self.bubble_frame, bg=bg_color)
        content_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self._create_content(content_frame, message, bg_color)
        
        # Нижняя строка с реакциями и статусом
        bottom_frame = tk.Frame(self.bubble_frame, bg=bg_color)
        bottom_frame.pack(fill=tk.X, padx=5, pady=(0, 3))
        
        # Кнопка для реакций
        self.reaction_btn = tk.Button(bottom_frame, text="➕", 
                                     font=('Arial', 10),
                                     bg=ui_settings.colors['button'],
                                     fg=ui_settings.colors['button_fg'],
                                     relief='flat', bd=1,
                                     command=self.show_reaction_picker)
        self.reaction_btn.pack(side=tk.LEFT, padx=2)
        
        # Фрейм для отображения реакций
        self.reactions_container = tk.Frame(bottom_frame, bg=bg_color)
        self.reactions_container.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # Отображаем существующие реакции
        self._update_reactions_display()
        
        # Статус доставки (только для своих сообщений)
        if is_own and self.status_manager:
            status_frame = tk.Frame(bottom_frame, bg=bg_color)
            status_frame.pack(side=tk.RIGHT, padx=5)
            
            existing_status = self.status_manager.get_message_status(self.message_id)
            if existing_status:
                initial_status = existing_status['status']
            else:
                initial_status = MessageStatus.SENDING
            
            status_widget = MessageStatusWidget(status_frame, self.message_id, initial_status)
            status_widget.pack()
            
            if self.message_id not in self.status_manager.messages:
                self.status_manager.register_message(self.message_id, status_widget)
    
    def _update_reactions_display(self):
        """Обновление отображения реакций"""
        # Очищаем контейнер
        for widget in self.reactions_container.winfo_children():
            widget.destroy()
        self.reaction_frames.clear()
        
        if not self.reactions:
            print(f"ℹ️ Нет реакций для отображения в сообщении {self.message_id}")
            return
        
        print(f"🔄 Отображение реакций для {self.message_id}: {self.reactions}")
        
        # Сортируем реакции для красивого отображения
        sorted_reactions = sorted(self.reactions.items())
        
        for emoji, users in sorted_reactions:
            if not users:
                continue
            
            count = len(users)
            has_current_user = self.current_username and self.current_username in users
            
            print(f"  - {emoji}: {users} (текущий пользователь в реакции: {has_current_user})")
            
            # Определяем цвет фона
            if has_current_user:
                bg_color = '#e3f2fd'  # Светло-голубой для своих реакций
                fg_color = '#1976d2'   # Темно-синий для текста
                border_color = '#90caf9'
            else:
                bg_color = '#f0f0f0'
                fg_color = '#333333'
                border_color = '#cccccc'
            
            # Создаем фрейм для реакции
            reaction_frame = tk.Frame(self.reactions_container, 
                                     bg=bg_color,
                                     relief='solid', 
                                     bd=1,
                                     highlightbackground=border_color,
                                     highlightcolor=border_color,
                                     highlightthickness=1)
            reaction_frame.pack(side=tk.LEFT, padx=2, pady=1)
            
            # Эмодзи
            emoji_label = tk.Label(reaction_frame, text=emoji, 
                                  font=('Segoe UI Emoji', 11),
                                  bg=bg_color, fg=fg_color)
            emoji_label.pack(side=tk.LEFT, padx=(3, 1), pady=1)
            
            # Счетчик
            count_label = tk.Label(reaction_frame, text=str(count),
                                  font=('Arial', 9),
                                  bg=bg_color, fg=fg_color)
            count_label.pack(side=tk.LEFT, padx=(1, 3), pady=1)
            
            # Сохраняем информацию о реакции
            self.reaction_frames.append({
                'frame': reaction_frame,
                'emoji': emoji,
                'has_current_user': has_current_user
            })
            
            # При клике на реакцию - добавляем/удаляем
            reaction_frame.bind("<Button-1>", lambda e, e2=emoji: self.toggle_reaction(e2))
            emoji_label.bind("<Button-1>", lambda e, e2=emoji: self.toggle_reaction(e2))
            count_label.bind("<Button-1>", lambda e, e2=emoji: self.toggle_reaction(e2))
            
            # При наведении - меняем фон
            def on_enter(e, frame=reaction_frame, bg=bg_color):
                frame.config(bg='#e0e0e0')
                for child in frame.winfo_children():
                    child.config(bg='#e0e0e0')
            
            def on_leave(e, frame=reaction_frame, bg=bg_color):
                frame.config(bg=bg)
                for child in frame.winfo_children():
                    child.config(bg=bg)
            
            reaction_frame.bind("<Enter>", on_enter)
            reaction_frame.bind("<Leave>", on_leave)
            emoji_label.bind("<Enter>", on_enter)
            emoji_label.bind("<Leave>", on_leave)
            count_label.bind("<Enter>", on_enter)
            count_label.bind("<Leave>", on_leave)
    
    def toggle_reaction(self, emoji):
        """Переключение реакции (добавить/удалить)"""
        if not self.current_username:
            print("⚠️ Не определен текущий пользователь")
            return
        
        # Проверяем, есть ли уже такая реакция от текущего пользователя
        has_reaction = False
        if emoji in self.reactions and self.current_username in self.reactions[emoji]:
            has_reaction = True
        
        print(f"🔄 Переключение реакции {emoji} для {self.message_id}, has_reaction={has_reaction}")
        print(f"👤 Текущий пользователь: {self.current_username}")
        print(f"📊 Текущие реакции: {self.reactions}")
        
        # ВАЖНО: сразу обновляем локально для мгновенного отклика
        if has_reaction:
            # Удаляем реакцию
            if emoji in self.reactions:
                if self.current_username in self.reactions[emoji]:
                    self.reactions[emoji].remove(self.current_username)
                    if not self.reactions[emoji]:
                        del self.reactions[emoji]
        else:
            # Добавляем реакцию
            if emoji not in self.reactions:
                self.reactions[emoji] = []
            if self.current_username not in self.reactions[emoji]:
                self.reactions[emoji].append(self.current_username)
        
        # Обновляем отображение
        self._update_reactions_display()
        
        # Вызываем колбэк с флагом удаления
        if self.on_reaction_click:
            self.on_reaction_click(self.message_id, emoji, has_reaction)
        else:
            print("⚠️ on_reaction_click не установлен")
    
    def update_reactions(self, new_reactions):
        """Обновление реакций извне"""
        print(f"🔄 Обновление реакций для {self.message_id}: {new_reactions}")
        print(f"   Старые реакции: {self.reactions}")
        print(f"   Новые реакции: {new_reactions}")
        
        # Обновляем внутренние данные
        self.reactions = new_reactions.copy() if new_reactions else {}
        
        # Обновляем отображение
        self._update_reactions_display()
        
        print(f"   Реакции после обновления: {self.reactions}")
    
    def _create_content(self, parent, message, bg_color):
        """Создание содержимого в зависимости от типа"""
        msg_type = message.get('type', 'text')
        
        if msg_type == 'text':
            self._create_text_content(parent, message, bg_color)
        elif msg_type == 'image':
            self._create_image_content(parent, message, bg_color)
        elif msg_type == 'video':
            self._create_video_content(parent, message, bg_color)
        elif msg_type == 'voice':
            self._create_voice_content(parent, message, bg_color)
        elif msg_type == 'audio_file':
            self._create_audio_file_content(parent, message, bg_color)
        elif 'file_path' in message:
            self._create_file_content(parent, message, bg_color)
    
    def _create_text_content(self, parent, message, bg_color):
        """Текстовое сообщение с поддержкой эмодзи"""
        text = message['message']
        
        # Проверяем, есть ли в тексте эмодзи
        has_emoji = any(ord(char) > 0x1000 for char in text)
        
        if has_emoji:
            # Используем Label для лучшего отображения эмодзи
            # Разбиваем текст на части и отображаем их с правильными шрифтами
            text_frame = tk.Frame(parent, bg=bg_color)
            text_frame.pack(fill=tk.X)
            
            # Функция для определения, является ли символ эмодзи
            def is_emoji(char):
                code = ord(char)
                # Диапазоны эмодзи
                return (0x1F300 <= code <= 0x1F9FF or  # Разные символы и пиктограммы
                        0x2600 <= code <= 0x26FF or    # Разные символы
                        0x2700 <= code <= 0x27BF or    # Символы Dingbats
                        0xFE00 <= code <= 0xFE0F or    # Варианты селекторов
                        0x1F1E6 <= code <= 0x1F1FF or  # Флаги
                        code > 0x1000)                  # Другие символы
            
            i = 0
            while i < len(text):
                if is_emoji(text[i]):
                    # Эмодзи - используем большой шрифт
                    emoji_label = tk.Label(text_frame, text=text[i], 
                                          font=('Segoe UI Emoji', 16),
                                          bg=bg_color, fg=self.ui_settings.colors['fg'])
                    emoji_label.pack(side=tk.LEFT, padx=1)
                    i += 1
                else:
                    # Обычный текст - собираем последовательность
                    start = i
                    while i < len(text) and not is_emoji(text[i]):
                        i += 1
                    text_part = text[start:i]
                    if text_part:
                        text_label = tk.Label(text_frame, text=text_part,
                                             font=self.ui_settings.main_font,
                                             bg=bg_color, fg=self.ui_settings.colors['fg'])
                        text_label.pack(side=tk.LEFT)
        else:
            # Если нет эмодзи, используем обычный Text для переноса слов
            text_widget = tk.Text(parent, wrap=tk.WORD, height=1,
                                  font=self.ui_settings.main_font,
                                  bg=bg_color, fg=self.ui_settings.colors['fg'],
                                  bd=0, highlightthickness=0)
            text_widget.insert('1.0', text)
            text_widget.config(state='disabled')
            text_widget.pack(fill=tk.X)
    
    def _create_image_content(self, parent, message, bg_color):
        """Изображение"""
        frame = tk.Frame(parent, bg=bg_color)
        frame.pack(fill=tk.X)
        
        info_label = tk.Label(frame, text="🖼️ Изображение", 
                             font=self.ui_settings.bold_font,
                             fg='green', bg=bg_color)
        info_label.pack(anchor='w')
        
        view_btn = tk.Button(frame, text="👁️ Просмотреть", 
                            command=lambda: self.on_image_click(message['image_data'], message['filename']),
                            bg=self.ui_settings.colors['button'],
                            fg=self.ui_settings.colors['button_fg'])
        view_btn.pack(anchor='w', pady=2)
        
        size_str = self._get_file_size_str(message.get('file_size', 0))
        size_label = tk.Label(frame, text=f"Размер: {size_str}",
                             font=self.ui_settings.small_font,
                             fg=self.ui_settings.colors['timestamp'],
                             bg=bg_color)
        size_label.pack(anchor='w')
    
    def _create_video_content(self, parent, message, bg_color):
        """Видео"""
        frame = tk.Frame(parent, bg=bg_color)
        frame.pack(fill=tk.X)
        
        info_label = tk.Label(frame, text="🎥 Видеофайл", 
                             font=self.ui_settings.bold_font,
                             fg='purple', bg=bg_color)
        info_label.pack(anchor='w')
        
        play_btn = tk.Button(frame, text="▶️ Воспроизвести", 
                            command=lambda: self.on_video_click(message['video_data'], message['filename']),
                            bg=self.ui_settings.colors['button'],
                            fg=self.ui_settings.colors['button_fg'])
        play_btn.pack(anchor='w', pady=2)
        
        size_str = self._get_file_size_str(message.get('file_size', 0))
        size_label = tk.Label(frame, text=f"Размер: {size_str}",
                             font=self.ui_settings.small_font,
                             fg=self.ui_settings.colors['timestamp'],
                             bg=bg_color)
        size_label.pack(anchor='w')
    
    def _create_voice_content(self, parent, message, bg_color):
        """Голосовое сообщение"""
        self.voice_player = VoiceMessagePlayer()
        self.voice_widget = VoiceMessageWidget(
            parent,
            message,
            on_play=self.on_voice_play,
            on_pause=lambda: self.voice_player.pause(),
            on_resume=lambda: self.voice_player.resume(),
            on_stop=lambda: self.voice_player.stop(),
            on_seek=lambda pos: self.voice_player.seek(pos)
        )
        self.voice_widget.pack(fill=tk.X)
    
    def _create_file_content(self, parent, message, bg_color):
        """Файл"""
        frame = tk.Frame(parent, bg=bg_color)
        frame.pack(fill=tk.X)
        
        info_label = tk.Label(frame, text="📎 Вложение", 
                             font=self.ui_settings.bold_font,
                             fg='blue', bg=bg_color)
        info_label.pack(anchor='w')
        
        filename = message['message'].replace('[Файл: ', '').replace(']', '')
        name_label = tk.Label(frame, text=f"Файл: {filename}",
                             font=self.ui_settings.small_font,
                             fg=self.ui_settings.colors['fg'],
                             bg=bg_color)
        name_label.pack(anchor='w', pady=2)
    
    def _create_audio_file_content(self, parent, message, bg_color):
        """Аудиофайл (отличается от голосового сообщения)"""
        frame = tk.Frame(parent, bg=bg_color)
        frame.pack(fill=tk.X)
        
        # Верхняя строка с иконкой и названием
        top_frame = tk.Frame(frame, bg=bg_color)
        top_frame.pack(fill=tk.X, pady=(0, 5))
        
        # Иконка в зависимости от формата
        filename = message.get('filename', 'audio.mp3')
        if filename.lower().endswith(('.mp3', '.m4a', '.aac')):
            icon = "🎵"
            icon_color = '#FF6B6B'  # красноватый
        elif filename.lower().endswith('.wav'):
            icon = "🎶"
            icon_color = '#4ECDC4'  # бирюзовый
        elif filename.lower().endswith(('.flac', '.ape')):
            icon = "💿"
            icon_color = '#95E1D3'  # мятный
        else:
            icon = "🎧"
            icon_color = '#A8E6CF'  # светло-зеленый
        
        icon_label = tk.Label(top_frame, text=icon, font=('Arial', 24),
                              bg=bg_color, fg=icon_color)
        icon_label.pack(side=tk.LEFT, padx=(0, 10))
        
        # Информация о файле
        info_frame = tk.Frame(top_frame, bg=bg_color)
        info_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        name_label = tk.Label(info_frame, text=filename, 
                              font=self.ui_settings.bold_font,
                              bg=bg_color, fg=self.ui_settings.colors['fg'],
                              wraplength=300)
        name_label.pack(anchor='w')
        
        # Размер файла
        file_size = message.get('file_size', 0)
        size_str = self._get_file_size_str(file_size)
        
        size_label = tk.Label(info_frame, text=f"Размер: {size_str}",
                              font=self.ui_settings.small_font,
                              bg=bg_color, fg=self.ui_settings.colors['timestamp'])
        size_label.pack(anchor='w')
        
        # Кнопки действий
        btn_frame = tk.Frame(frame, bg=bg_color)
        btn_frame.pack(fill=tk.X, pady=(5, 0))
        
        # Проверяем, есть ли обработчик
        if self.on_audio_file_click:
            play_btn = tk.Button(btn_frame, text="▶ Прослушать", 
                                 font=('Arial', 9, 'bold'),
                                 bg='#4CAF50', fg='white',
                                 padx=10, pady=3,
                                 command=lambda: self.on_audio_file_click(message))
            play_btn.pack(side=tk.LEFT, padx=(0, 5))
        else:
            # Если обработчика нет, показываем неактивную кнопку
            play_btn = tk.Button(btn_frame, text="▶ Прослушать", 
                                 font=('Arial', 9, 'bold'),
                                 bg='#cccccc', fg='#666666',
                                 padx=10, pady=3,
                                 state='disabled')
            play_btn.pack(side=tk.LEFT, padx=(0, 5))
            print("⚠️ on_audio_file_click не установлен")
        
        save_btn = tk.Button(btn_frame, text="💾 Скачать", 
                             font=('Arial', 9, 'bold'),
                             bg='#2196F3', fg='white',
                             padx=10, pady=3,
                             command=lambda: self.save_audio_file(message))
        save_btn.pack(side=tk.LEFT)
        
        # Информация о формате
        ext = os.path.splitext(filename)[1].upper().replace('.', '')
        if ext:
            format_label = tk.Label(frame, text=f"Формат: {ext}", 
                                    font=self.ui_settings.small_font,
                                    bg=bg_color, fg=self.ui_settings.colors['timestamp'])
            format_label.pack(anchor='w', pady=(5, 0))
    
    def save_audio_file(self, message):
        """Сохранить аудиофайл"""
        from tkinter import filedialog, messagebox
        import base64
        
        filename = message.get('filename', 'audio.mp3')
        audio_data = message.get('audio_data', '')
        
        if not audio_data:
            messagebox.showerror("Ошибка", "Данные аудиофайла отсутствуют")
            return
        
        save_filename = filedialog.asksaveasfilename(
            initialfile=filename,
            defaultextension=os.path.splitext(filename)[1],
            filetypes=[("Аудиофайлы", "*.mp3 *.wav *.flac *.aac *.ogg *.m4a"), 
                      ("Все файлы", "*.*")]
        )
        
        if save_filename:
            try:
                audio_bytes = base64.b64decode(audio_data)
                with open(save_filename, 'wb') as f:
                    f.write(audio_bytes)
                messagebox.showinfo("Успех", f"Файл сохранён:\n{save_filename}")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{str(e)}")
    
    def _get_file_size_str(self, size_bytes):
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024**2:
            return f"{size_bytes/1024:.1f} KB"
        elif size_bytes < 1024**3:
            return f"{size_bytes/1024**2:.1f} MB"
        elif size_bytes < 1024**4:
            return f"{size_bytes/1024**3:.1f} GB"
        return f"{size_bytes/1024**4:.1f} TB"
    
    def show_reaction_picker(self):
        """Показать выбор реакции"""
        print(f"🎯 Нажата кнопка реакции для сообщения {self.message_id}")
        
        if not self.reaction_btn:
            print("❌ Кнопка реакции не найдена!")
            return
        
        try:
            self.reaction_btn.update_idletasks()
            self.update_idletasks()
            
            x = self.reaction_btn.winfo_rootx()
            y = self.reaction_btn.winfo_rooty() + self.reaction_btn.winfo_height() + 5
            
            picker = ReactionPicker(self, self.message_id, self.add_reaction)
            picker.show(x, y)
            print("✅ ReactionPicker создан и показан")
        except Exception as e:
            print(f"❌ Ошибка создания ReactionPicker: {e}")
    
    def add_reaction(self, message_id, emoji, is_remove=False):
        """Добавить или удалить реакцию"""
        action = "удаление" if is_remove else "добавление"
        print(f"👍 {action} реакции {emoji} к сообщению {message_id}")
        
        # ВАЖНО: Сразу обновляем локально для мгновенного отклика
        if is_remove:
            # Удаляем реакцию
            if emoji in self.reactions:
                if self.current_username in self.reactions[emoji]:
                    self.reactions[emoji].remove(self.current_username)
                    if not self.reactions[emoji]:
                        del self.reactions[emoji]
                    print(f"✅ Реакция {emoji} удалена локально")
        else:
            # Добавляем реакцию
            if emoji not in self.reactions:
                self.reactions[emoji] = []
            if self.current_username not in self.reactions[emoji]:
                self.reactions[emoji].append(self.current_username)
                print(f"✅ Реакция {emoji} добавлена локально")
        
        # Обновляем отображение
        self._update_reactions_display()
        
        # Отправляем на сервер
        if self.on_reaction_click:
            try:
                self.on_reaction_click(message_id, emoji, is_remove)
            except Exception as e:
                print(f"❌ Ошибка при вызове on_reaction_click: {e}")
    
    def show_reaction_users(self, emoji):
        """Показать, кто поставил реакцию"""
        if emoji in self.reactions:
            users = self.reactions[emoji]
            if users:
                user_list = ", ".join(users)
                messagebox.showinfo("Реакции", f"{emoji}: {user_list}")

    def force_update(self):
        """Принудительное обновление отображения"""
        print(f"🔄 Принудительное обновление пузырька {self.message_id}")
        self._update_reactions_display()

    def update_reactions_from_list(self, new_reactions):
        """Обновление реакций из виртуального списка"""
        self.reactions = new_reactions.copy() if new_reactions else {}
        self._update_reactions_display()
