import tkinter as tk
from tkinter import ttk
from .group_audio import GroupAudioEngine

class GroupCallWindow:
    """Окно группового звонка"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, room_name,
                 network, on_leave=None, on_end=None):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Групповой звонок: {room_name}")
        self.window.geometry("400x500")
        self.window.protocol("WM_DELETE_WINDOW", self.leave_call)
        
        self.username = username
        self.room_name = room_name
        self.network = network
        self.on_leave = on_leave
        self.on_end = on_end
        self.participants = [username]
        self.is_creator = False
        self.is_closing = False
        self.call_active = True
        
        # Уведомляем NetworkManager о начале группового звонка (с проверкой)
        if self.network:
            try:
                if hasattr(self.network, 'set_in_call'):
                    self.network.set_in_call(True)
                    print(f"📞 Уведомление NetworkManager: начало группового звонка в комнате {room_name}")
                else:
                    print(f"⚠️ NetworkManager не имеет метода set_in_call")
            except Exception as e:
                print(f"⚠️ Ошибка при уведомлении NetworkManager: {e}")
        
        self.audio_engine = GroupAudioEngine(
            username, 
            audio_manager, 
            self._send_audio
        )
        
        self.create_ui()
    
    def create_ui(self):
        """Создание интерфейса"""
        try:
            main = ttk.Frame(self.window, padding=20)
            main.pack(fill=tk.BOTH, expand=True)
            
            # Заголовок
            ttk.Label(main, text="👥 Групповой звонок", 
                     font=('Arial', 16, 'bold')).pack()
            ttk.Label(main, text=f"Комната: {self.room_name}").pack()
            
            # Кнопка MUTE
            self.mute_btn = tk.Button(main, text="🔊 Микрофон ВКЛ", 
                                       bg='#4CAF50', fg='white',
                                       width=20, height=2,
                                       command=self.toggle_mute)
            self.mute_btn.pack(pady=10)
            
            # Список участников
            list_frame = ttk.LabelFrame(main, text="Участники")
            list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
            
            self.participants_list = tk.Listbox(list_frame, height=10, font=('Arial', 10))
            self.participants_list.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
            self.update_participants_list()
            
            # Кнопки действий
            btn_frame = ttk.Frame(main)
            btn_frame.pack(fill=tk.X, pady=10)
            
            self.leave_btn = tk.Button(btn_frame, text="🚪 Покинуть комнату", 
                                        bg='#FF9800', fg='white',
                                        width=15, height=2,
                                        command=self.leave_call)
            self.leave_btn.pack(side=tk.LEFT, padx=5)
            
            self.end_btn = tk.Button(btn_frame, text="❌ Завершить для всех", 
                                      bg='#f44336', fg='white',
                                      width=15, height=2,
                                      command=self.end_call)
            self.end_btn.pack(side=tk.RIGHT, padx=5)
            self.end_btn.pack_forget()  # Скрыта по умолчанию
            
            print(f"✅ Интерфейс группового звонка создан для комнаты {self.room_name}")
            
        except Exception as e:
            print(f"❌ Ошибка при создании интерфейса: {e}")
            import traceback
            traceback.print_exc()
    
    def set_creator(self, is_creator):
        """Установить статус создателя"""
        self.is_creator = is_creator
        if is_creator:
            self.end_btn.pack(side=tk.RIGHT, padx=5)
        else:
            self.end_btn.pack_forget()
    
    def start(self):
        """Запустить звонок"""
        if self.is_closing:
            return
        print(f"🎵 Запуск группового звонка в комнате {self.room_name}")
        self.audio_engine.start()
    
    def _send_audio(self, audio_base64):
        """Отправка аудио через сеть"""
        if not self.is_closing and self.network:
            self.network.send({
                'type': 'group_audio',
                'room': self.room_name,
                'audio': audio_base64,
                'from': self.username
            })
    
    def receive_audio(self, from_user, audio_base64):
        """Получение аудио от участника"""
        if not self.is_closing:
            self.audio_engine.receive_audio(from_user, audio_base64)
    
    def toggle_mute(self):
        """Переключить mute"""
        muted = self.audio_engine.toggle_mute()
        if muted:
            self.mute_btn.config(text="🔇 Микрофон ВЫКЛ", bg='#f44336')
        else:
            self.mute_btn.config(text="🔊 Микрофон ВКЛ", bg='#4CAF50')
    
    def add_participant(self, username):
        """Добавить участника"""
        if username not in self.participants:
            self.participants.append(username)
            self.audio_engine.add_participant(username)
            self.update_participants_list()
            print(f"👤 {username} добавлен в список участников")
    
    def remove_participant(self, username):
        """Удалить участника"""
        if username in self.participants:
            self.participants.remove(username)
            self.audio_engine.remove_participant(username)
            self.update_participants_list()
            print(f"👤 {username} удален из списка участников")
    
    def update_participants_list(self):
        """Обновить список участников"""
        if self.is_closing:
            return
        try:
            self.participants_list.delete(0, tk.END)
            for p in sorted(self.participants):
                if p == self.username:
                    self.participants_list.insert(tk.END, f"👤 {p} (Вы)")
                else:
                    self.participants_list.insert(tk.END, f"👤 {p}")
        except:
            pass
    
    def leave_call(self):
        """Покинуть комнату (не завершая звонок для всех)"""
        if self.is_closing:
            return
        
        print(f"🚪 {self.username} покидает комнату {self.room_name}")
        self.is_closing = True
        self.call_active = False
        
        # Останавливаем аудио
        self.audio_engine.cleanup()
        
        # Уведомляем NetworkManager о завершении звонка (с проверкой)
        if self.network:
            try:
                if hasattr(self.network, 'set_in_call'):
                    self.network.set_in_call(False)
                    print(f"📞 Уведомление NetworkManager: завершение группового звонка в комнате {self.room_name}")
            except Exception as e:
                print(f"⚠️ Ошибка при уведомлении NetworkManager: {e}")
        
        # Вызываем колбэк
        if self.on_leave:
            self.on_leave(self.room_name)
        
        # Закрываем окно
        try:
            self.window.destroy()
        except:
            pass
    
    def end_call(self):
        """Завершить звонок для всех (только для создателя)"""
        if self.is_closing or not self.is_creator:
            return
        
        print(f"❌ {self.username} завершает звонок в комнате {self.room_name}")
        self.is_closing = True
        self.call_active = False
        
        # Останавливаем аудио
        self.audio_engine.cleanup()
        
        # Уведомляем NetworkManager о завершении звонка (с проверкой)
        if self.network:
            try:
                if hasattr(self.network, 'set_in_call'):
                    self.network.set_in_call(False)
                    print(f"📞 Уведомление NetworkManager: завершение группового звонка в комнате {self.room_name}")
            except Exception as e:
                print(f"⚠️ Ошибка при уведомлении NetworkManager: {e}")
        
        # Вызываем колбэк
        if self.on_end:
            self.on_end(self.room_name)
        
        # Обновляем интерфейс
        try:
            self.mute_btn.config(state='disabled')
            self.leave_btn.config(state='disabled')
            self.end_btn.config(state='disabled')
            
            # Добавляем сообщение о завершении
            status_label = ttk.Label(self.window, text="⏳ Завершение звонка...", 
                                     foreground='orange')
            status_label.pack()
        except:
            pass
        
        # Ждем подтверждения от сервера 3 секунды, затем закрываем принудительно
        self.window.after(3000, self._check_and_close)
    
    def _check_and_close(self):
        """Проверка и принудительное закрытие"""
        if self.is_closing:
            print(f"⚠️ Принудительное закрытие окна комнаты {self.room_name}")
            try:
                self.window.destroy()
            except:
                pass
    
    def force_cleanup(self):
        """Принудительная очистка (по сигналу с сервера)"""
        if self.is_closing:
            return
        
        print(f"🧹 Получен сигнал о завершении комнаты {self.room_name}")
        self.is_closing = True
        self.call_active = False
        
        # Останавливаем аудио
        self.audio_engine.cleanup()
        
        # Уведомляем NetworkManager о завершении звонка (с проверкой)
        if self.network:
            try:
                if hasattr(self.network, 'set_in_call'):
                    self.network.set_in_call(False)
                    print(f"📞 Уведомление NetworkManager: завершение группового звонка в комнате {self.room_name}")
            except Exception as e:
                print(f"⚠️ Ошибка при уведомлении NetworkManager: {e}")
        
        # Закрываем окно сразу
        try:
            self.window.destroy()
        except:
            pass
