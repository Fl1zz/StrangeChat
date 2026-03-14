import tkinter as tk
from tkinter import ttk
import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time

class CallWindow:
    """Окно звонка"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, is_caller=False, call_id=None, 
                 on_accept=None, on_reject=None, on_end=None, on_audio_send=None):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Звонок с {username}")
        self.window.geometry("350x300")
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()
        
        self.username = username
        self.audio_manager = audio_manager
        self.ui_settings = ui_settings
        self.is_caller = is_caller
        self.call_id = call_id
        self.on_accept = on_accept
        self.on_reject = on_reject
        self.on_end = on_end
        self.on_audio_send = on_audio_send
        self.call_active = False
        self.call_answered = False
        
        # Параметры аудио
        self.sample_rate = 16000
        self.channels = 1
        self.dtype = 'int16'
        self.chunk_size = 320
        
        self.audio_queue = queue.Queue(maxsize=10)
        self.is_recording = False
        self.is_playing = False
        self.should_run = True
        
        self.timer_seconds = 0
        self.timer_running = False
        self.start_time = None
        
        self.create_ui()
        self.window.protocol("WM_DELETE_WINDOW", self.end_call)
    
    def create_ui(self):
        main_frame = ttk.Frame(self.window, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_label = ttk.Label(main_frame, text="", font=('Arial', 14, 'bold'))
        self.status_label.pack(pady=10)
        
        self.timer_label = ttk.Label(main_frame, text="00:00", font=('Arial', 24, 'bold'))
        self.timer_label.pack(pady=5)
        
        self.button_frame = ttk.Frame(main_frame)
        self.button_frame.pack(pady=20)
        
        if self.is_caller:
            self.status_label.config(text=f"📞 Звоним {self.username}...")
            self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
            self.end_btn.pack()
        else:
            self.status_label.config(text=f"📞 {self.username} звонит...")
            
            self.accept_btn = ttk.Button(
                self.button_frame, 
                text="✅ Ответить", 
                command=self.accept_call,
                width=15
            )
            self.accept_btn.pack(side=tk.LEFT, padx=5)
            
            self.reject_btn = ttk.Button(
                self.button_frame, 
                text="❌ Отклонить", 
                command=self.reject_call,
                width=15
            )
            self.reject_btn.pack(side=tk.RIGHT, padx=5)
    
    def accept_call(self):
        """Принять звонок"""
        print("✅ Принимаем звонок")
        self.call_active = True
        self.call_answered = True
        self.start_time = time.time()
        self.status_label.config(text="🔴 Разговор...")
        
        self.timer_running = True
        self.update_timer()
        
        # ВАЖНО: запускаем аудио сразу
        self.start_audio()
        
        # Обновляем интерфейс
        for widget in self.button_frame.winfo_children():
            widget.destroy()
        
        self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
        self.end_btn.pack()
        
        # Вызываем колбэк
        if self.on_accept:
            self.on_accept()
    
    def reject_call(self):
        """Отклонить звонок"""
        print("❌ Звонок отклонен")
        self.cleanup()
        if self.on_reject:
            self.on_reject()
        self.window.destroy()
    
    def end_call(self):
        """Завершить звонок"""
        print("📴 Завершение звонка")
        self.call_active = False
        self.timer_running = False
        self.should_run = False
        
        if self.on_end:
            self.on_end(self.call_answered)
        
        self.cleanup()
        self.window.destroy()
    
    def call_connected(self):
        """Звонок соединен (для исходящего)"""
        print("🔊 Звонок соединен")
        self.call_active = True
        self.call_answered = True
        self.start_time = time.time()
        self.status_label.config(text="🔴 Разговор...")
        
        self.timer_running = True
        self.update_timer()
        
        # ВАЖНО: запускаем аудио сразу
        self.start_audio()
        
        for widget in self.button_frame.winfo_children():
            widget.destroy()
        
        self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
        self.end_btn.pack()
    
    def start_audio(self):
        """Запуск аудио потоков"""
        print("🎤 Запуск аудио...")
        self.is_recording = True
        self.is_playing = True
        self.should_run = True
        
        # Поток записи
        def record_thread():
            try:
                with sd.InputStream(
                    device=self.audio_manager.input_device['id'],
                    channels=self.channels,
                    samplerate=self.sample_rate,
                    dtype=self.dtype,
                    blocksize=self.chunk_size
                ) as stream:
                    print("🎤 Запись запущена")
                    while self.is_recording and self.should_run:
                        data, _ = stream.read(self.chunk_size)
                        if self.call_active and self.on_audio_send:
                            audio_bytes = data.tobytes()
                            audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
                            self.on_audio_send(audio_base64)
            except Exception as e:
                print(f"Ошибка записи: {e}")
        
        # Поток воспроизведения
        def play_thread():
            try:
                with sd.OutputStream(
                    device=self.audio_manager.output_device['id'],
                    channels=self.channels,
                    samplerate=self.sample_rate,
                    dtype=self.dtype
                ) as stream:
                    print("🔊 Воспроизведение запущено")
                    while self.is_playing and self.should_run:
                        try:
                            audio_base64 = self.audio_queue.get(timeout=0.1)
                            audio_bytes = base64.b64decode(audio_base64)
                            audio_data = np.frombuffer(audio_bytes, dtype=self.dtype)
                            stream.write(audio_data)
                        except queue.Empty:
                            continue
                        except Exception as e:
                            print(f"Ошибка воспроизведения: {e}")
            except Exception as e:
                print(f"Ошибка потока: {e}")
        
        threading.Thread(target=record_thread, daemon=True).start()
        threading.Thread(target=play_thread, daemon=True).start()
    
    def receive_audio(self, audio_base64):
        """Получение аудио"""
        if self.call_active:
            try:
                self.audio_queue.put_nowait(audio_base64)
            except queue.Full:
                pass
    
    def cleanup(self):
        """Очистка"""
        print("🧹 Очистка ресурсов")
        self.is_recording = False
        self.is_playing = False
        self.should_run = False
        
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except:
                pass
    
    def update_timer(self):
        """Обновление таймера"""
        if self.timer_running and self.start_time:
            elapsed = int(time.time() - self.start_time)
            minutes = elapsed // 60
            seconds = elapsed % 60
            self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            self.window.after(1000, self.update_timer)
