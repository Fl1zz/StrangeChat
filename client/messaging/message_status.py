import tkinter as tk
from tkinter import ttk
from datetime import datetime
import threading

class MessageStatus:
    """Статусы доставки сообщений"""
    SENDING = "sending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    
    @staticmethod
    def get_icon(status):
        icons = {
            MessageStatus.SENDING: "⏳",
            MessageStatus.SENT: "✓",
            MessageStatus.DELIVERED: "✓✓",
            MessageStatus.READ: "👁",
            MessageStatus.FAILED: "❌"
        }
        return icons.get(status, "⏳")
    
    @staticmethod
    def get_color(status):
        colors = {
            MessageStatus.SENDING: "gray",
            MessageStatus.SENT: "blue",
            MessageStatus.DELIVERED: "green",
            MessageStatus.READ: "purple",
            MessageStatus.FAILED: "red"
        }
        return colors.get(status, "gray")

class MessageStatusWidget(tk.Frame):
    """Виджет статуса сообщения"""
    
    def __init__(self, parent, message_id, status=MessageStatus.SENDING):
        super().__init__(parent)
        
        self.message_id = message_id
        self.status = status
        self.sent_time = datetime.now()
        self.delivered_time = None
        self.read_time = None
        
        # Сохраняем ссылку на корневое окно для after()
        self.root = self.winfo_toplevel()
        
        self.setup_ui()
        self.update_status(status)
    
    def setup_ui(self):
        """Создание интерфейса"""
        # Используем обычные tk.Label для лучшего контроля цветов
        self.status_label = tk.Label(self, font=('Arial', 10), bg=self.master.cget('bg'))
        self.status_label.pack(side=tk.RIGHT, padx=2)
        
        self.time_label = tk.Label(self, font=('Arial', 8), bg=self.master.cget('bg'))
        self.time_label.pack(side=tk.RIGHT, padx=2)
    
    def update_status(self, new_status):
        """Обновление статуса"""
        old_status = self.status
        self.status = new_status
        icon = MessageStatus.get_icon(new_status)
        color = MessageStatus.get_color(new_status)
        
        print(f"🔄 Статус сообщения {self.message_id}: {old_status} -> {new_status} (иконка: {icon})")
        
        # Обновляем отображение в главном потоке
        def update_ui():
            try:
                self.status_label.config(text=icon, foreground=color)
            except Exception as e:
                print(f"Ошибка обновления UI: {e}")
        
        # Если вызвано из другого потока, используем after
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, update_ui)
        else:
            update_ui()
        
        # Обновляем время в зависимости от статуса
        if new_status == MessageStatus.SENT:
            self.sent_time = datetime.now()
        elif new_status == MessageStatus.DELIVERED:
            self.delivered_time = datetime.now()
        elif new_status == MessageStatus.READ:
            self.read_time = datetime.now()
        
        self.update_time_display()
    
    def update_time_display(self):
        """Обновление отображения времени"""
        def update_ui():
            try:
                if self.status == MessageStatus.SENDING:
                    time_text = "отправка..."
                elif self.status == MessageStatus.FAILED:
                    time_text = "ошибка"
                else:
                    # Показываем время отправки
                    time_text = self.sent_time.strftime("%H:%M")
                
                self.time_label.config(text=time_text)
            except Exception as e:
                print(f"Ошибка обновления времени: {e}")
        
        if threading.current_thread() is not threading.main_thread():
            self.root.after(0, update_ui)
        else:
            update_ui()
    
    def get_status_info(self):
        """Получить информацию о статусе"""
        return {
            'status': self.status,
            'sent_time': self.sent_time,
            'delivered_time': self.delivered_time,
            'read_time': self.read_time
        }

class MessageStatusManager:
    """Менеджер статусов сообщений"""
    
    def __init__(self):
        self.messages = {}  # message_id -> MessageStatusWidget
        self.pending_confirmations = {}  # message_id -> callback
        print("📊 Менеджер статусов инициализирован")
    
    def register_message(self, message_id, status_widget):
        """Зарегистрировать сообщение"""
        self.messages[message_id] = status_widget
        print(f"📝 Зарегистрировано сообщение {message_id}")
    
    def update_status(self, message_id, new_status):
        """Обновить статус сообщения"""
        print(f"🔄 Обновление статуса {message_id}: -> {new_status}")
        
        if message_id in self.messages:
            # Обновляем статус виджета
            self.messages[message_id].update_status(new_status)
            
            # Если есть ожидающие подтверждения, вызываем callback
            if message_id in self.pending_confirmations:
                callback = self.pending_confirmations.pop(message_id)
                if callback:
                    def call_callback():
                        try:
                            callback(new_status)
                        except Exception as e:
                            print(f"Ошибка в callback: {e}")
                    
                    if threading.current_thread() is not threading.main_thread():
                        if message_id in self.messages:
                            self.messages[message_id].root.after(0, call_callback)
                        else:
                            callback(new_status)
                    else:
                        call_callback()
        else:
            print(f"⚠️ Сообщение {message_id} не найдено в менеджере статусов")
    
    def wait_for_confirmation(self, message_id, callback, timeout=30):
        """Ожидать подтверждения доставки"""
        self.pending_confirmations[message_id] = callback
        print(f"⏳ Ожидание подтверждения для {message_id} (таймаут {timeout}с)")
        
        # Таймаут
        def check_timeout():
            if message_id in self.pending_confirmations:
                print(f"⚠️ Таймаут ожидания подтверждения для {message_id}")
                callback = self.pending_confirmations.pop(message_id)
                if callback:
                    def call_callback():
                        try:
                            callback(MessageStatus.SENT)  # Меняем на SENT вместо FAILED
                        except Exception as e:
                            print(f"Ошибка в callback таймаута: {e}")
                    
                    # Находим root для вызова after
                    if message_id in self.messages:
                        self.messages[message_id].root.after(0, call_callback)
                    else:
                        callback(MessageStatus.SENT)
        
        timer = threading.Timer(timeout, check_timeout)
        timer.daemon = True
        timer.start()
    
    def get_message_status(self, message_id):
        """Получить статус сообщения"""
        if message_id in self.messages:
            return self.messages[message_id].get_status_info()
        return None
