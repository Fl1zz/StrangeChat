import tkinter as tk
from tkinter import ttk, messagebox
import threading
import numpy as np
import sounddevice as sd
import base64
from client.config import CHANNELS, DTYPE, CHUNK_SIZE, RECORD_TIMEOUT

class VoiceRecorder:
    """Запись голосовых сообщений"""
    
    def __init__(self, parent, audio_manager, ui_settings, on_record_complete):
        self.parent = parent
        self.audio_manager = audio_manager
        self.ui_settings = ui_settings
        self.on_record_complete = on_record_complete
        self.is_recording = False
        self.audio_frames = []
        self.stream = None
        
        self.window = tk.Toplevel(parent)
        self.window.title("Запись голосового сообщения")
        self.window.geometry("350x200")
        self.window.resizable(False, False)
        self.window.configure(bg=ui_settings.colors['bg'])
        self.window.transient(parent)
        self.window.grab_set()
        
        self.create_widgets()
    
    def create_widgets(self):
        main_frame = ttk.Frame(self.window, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_label = ttk.Label(main_frame, text="Нажмите кнопку для записи", 
                                      font=self.ui_settings.main_font)
        self.status_label.pack(pady=10)
        
        device_info = f"Микрофон: {self.audio_manager.input_device['name']}"
        ttk.Label(main_frame, text=device_info, font=self.ui_settings.small_font).pack()
        
        self.timer_label = ttk.Label(main_frame, text="00:00", 
                                     font=self.ui_settings.bold_font)
        self.timer_label.pack(pady=10)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=10)
        
        self.record_btn = ttk.Button(button_frame, text="Запись", command=self.toggle_recording)
        self.record_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(button_frame, text="Стоп", command=self.stop_recording, state='disabled')
        self.stop_btn.pack(side=tk.RIGHT, padx=5)
        
        ttk.Button(main_frame, text="Отмена", command=self.cancel).pack(pady=5)
        
        self.timer_seconds = 0
        self.timer_running = False
    
    def toggle_recording(self):
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()
    
    def start_recording(self):
        self.is_recording = True
        self.audio_frames = []
        self.timer_seconds = 0
        self.timer_running = True
        
        self.status_label.config(text="Идет запись...", foreground="red")
        self.record_btn.config(text="Пауза")
        self.stop_btn.config(state='normal')
        
        self.start_audio_recording()
        self.update_timer()
    
    def start_audio_recording(self):
        try:
            self.stream = sd.InputStream(
                device=self.audio_manager.input_device['id'],
                channels=CHANNELS,
                samplerate=self.audio_manager.sample_rate,
                dtype=DTYPE,
                callback=self.audio_callback,
                blocksize=CHUNK_SIZE
            )
            self.stream.start()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось начать запись:\n{str(e)}")
            self.is_recording = False
    
    def audio_callback(self, indata, frames, time, status):
        if status:
            print(f"Статус записи: {status}")
        if self.is_recording:
            self.audio_frames.append(indata.copy())
    
    def stop_recording(self):
        self.is_recording = False
        self.timer_running = False
        
        if self.stream:
            self.stream.stop()
            self.stream.close()
        
        if self.audio_frames:
            audio_data = np.concatenate(self.audio_frames, axis=0)
            audio_bytes = audio_data.tobytes()
            audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
            self.on_record_complete(audio_base64, self.timer_seconds, self.audio_manager.sample_rate)
        
        self.window.destroy()
    
    def cancel(self):
        self.is_recording = False
        self.timer_running = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
        self.window.destroy()
    
    def update_timer(self):
        if self.timer_running:
            self.timer_seconds += 1
            if self.timer_seconds > RECORD_TIMEOUT:
                self.stop_recording()
                return
            minutes = self.timer_seconds // 60
            seconds = self.timer_seconds % 60
            self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            self.window.after(1000, self.update_timer)
