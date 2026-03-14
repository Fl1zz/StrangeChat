import tkinter as tk
from tkinter import ttk
import threading
import queue
import time

class NotificationManager:
    """Менеджер всплывающих уведомлений"""
    
    def __init__(self, parent):
        self.parent = parent
        self.notification_queue = queue.Queue()
        self.active_notifications = []
        self.is_processing = False
        self.start_processor()
    
    def start_processor(self):
        """Запуск обработчика очереди уведомлений"""
        def process():
            while True:
                try:
                    # Получаем уведомление из очереди (ждём до 1 секунды)
                    notification = self.notification_queue.get(timeout=1)
                    # Показываем его в главном потоке
                    self.parent.after(0, lambda n=notification: self._show_notification(n))
                except queue.Empty:
                    continue
                except Exception as e:
                    print(f"Ошибка обработки уведомления: {e}")
        
        thread = threading.Thread(target=process, daemon=True)
        thread.start()
    
    def notify(self, title, message, notification_type="info", duration=3000):
        """
        Добавить уведомление в очередь
        
        Args:
            title: заголовок уведомления
            message: текст уведомления
            notification_type: тип ("info", "success", "warning", "error")
            duration: время показа в мс (0 - бесконечно)
        """
        self.notification_queue.put({
            'title': title,
            'message': message,
            'type': notification_type,
            'duration': duration,
            'timestamp': time.time()
        })
    
    def _show_notification(self, notification):
        """Показать уведомление (вызывается в главном потоке)"""
        # Определяем цвета в зависимости от типа
        colors = {
            "info": {"bg": "#2196F3", "fg": "white"},
            "success": {"bg": "#4CAF50", "fg": "white"},
            "warning": {"bg": "#FF9800", "fg": "white"},
            "error": {"bg": "#f44336", "fg": "white"}
        }
        color = colors.get(notification['type'], colors["info"])
        
        # Создаём окно уведомления
        notif = tk.Toplevel(self.parent)
        notif.overrideredirect(True)  # Убираем рамку окна
        notif.attributes('-topmost', True)  # Поверх всех окон
        
        # Настраиваем размер и положение
        notif_width = 300
        notif_height = 80
        
        # Позиция в правом верхнем углу
        screen_width = notif.winfo_screenwidth()
        x = screen_width - notif_width - 20
        y = 20 + len(self.active_notifications) * (notif_height + 10)
        
        notif.geometry(f"{notif_width}x{notif_height}+{x}+{y}")
        
        # Создаём содержимое
        frame = tk.Frame(notif, bg=color['bg'], relief='raised', bd=1)
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Заголовок
        title_label = tk.Label(frame, text=notification['title'], 
                               font=('Arial', 10, 'bold'),
                               bg=color['bg'], fg=color['fg'])
        title_label.pack(anchor='w', padx=10, pady=(5, 0))
        
        # Сообщение
        msg_label = tk.Label(frame, text=notification['message'],
                             font=('Arial', 9),
                             bg=color['bg'], fg=color['fg'],
                             wraplength=280, justify='left')
        msg_label.pack(anchor='w', padx=10, pady=(0, 5))
        
        # Кнопка закрытия (маленькая)
        close_btn = tk.Label(frame, text="✕", font=('Arial', 8),
                             bg=color['bg'], fg=color['fg'],
                             cursor='hand2')
        close_btn.place(x=notif_width-25, y=5)
        close_btn.bind('<Button-1>', lambda e: self._close_notification(notif))
        
        # Добавляем в список активных
        self.active_notifications.append(notif)
        
        # Автоматическое закрытие
        if notification['duration'] > 0:
            notif.after(notification['duration'], lambda: self._close_notification(notif))
        
        # Анимация появления
        self._fade_in(notif)
    
    def _fade_in(self, notif):
        """Анимация появления"""
        try:
            notif.attributes('-alpha', 0.0)
            for i in range(1, 11):
                alpha = i / 10.0
                notif.after(i * 20, lambda a=alpha: notif.attributes('-alpha', a))
        except:
            pass
    
    def _close_notification(self, notif):
        """Закрыть уведомление"""
        try:
            if notif in self.active_notifications:
                self.active_notifications.remove(notif)
            notif.destroy()
            # Обновляем позиции оставшихся уведомлений
            self._reposition_notifications()
        except:
            pass
    
    def _reposition_notifications(self):
        """Обновить позиции всех уведомлений"""
        for i, notif in enumerate(self.active_notifications):
            try:
                x = notif.winfo_x()
                new_y = 20 + i * 90
                notif.geometry(f"+{x}+{new_y}")
            except:
                pass
