import tkinter as tk
from tkinter import ttk
import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time
from collections import deque

# Opus ПОЛНОСТЬЮ ОТКЛЮЧЕН
OPUS_AVAILABLE = False
print("ℹ️ Используется PCM (без сжатия)")

class ProfessionalCallWindow:
    """Профессиональное окно звонка (только PCM)"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, is_caller=False, call_id=None, 
                 on_accept=None, on_reject=None, on_end=None, on_audio_send=None):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Звонок с {username}")
        self.window.geometry("400x400")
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
        
        # Параметры аудио - только PCM
        self.sample_rate = 16000  # 16 kHz оптимально для голоса
        self.channels = 1
        self.dtype = 'int16'
        self.frame_duration = 0.02  # 20ms фреймы
        self.frame_size = int(self.sample_rate * self.frame_duration)  # 320 сэмплов
        
        # Opus НЕ ИСПОЛЬЗУЕТСЯ
        self.opus_available = False
        
        # Jitter буфер
        self.jitter_buffer = deque(maxlen=8)
        self.jitter_buffer_target = 4
        self.sequence_number = 0
        self.last_sequence = -1
        self.packets_lost = 0
        
        # Очереди
        self.audio_queue = queue.Queue(maxsize=30)
        
        # Статистика
        self.packets_sent = 0
        self.packets_received = 0
        self.bytes_sent = 0
        self.bytes_received = 0
        self.start_time = None
        
        # Флаги
        self.is_recording = False
        self.is_playing = False
        self.should_run = True
        self.timer_running = False
        self.stats_running = False
        
        self.create_ui()
        self.window.protocol("WM_DELETE_WINDOW", self.end_call)
    
    def create_ui(self):
        """Создание интерфейса"""
        main_frame = ttk.Frame(self.window, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        self.status_label = ttk.Label(main_frame, text="", font=('Arial', 14, 'bold'))
        self.status_label.pack(pady=10)
        
        self.timer_label = ttk.Label(main_frame, text="00:00", font=('Arial', 28, 'bold'))
        self.timer_label.pack(pady=5)
        
        # Информация о кодеке
        ttk.Label(main_frame, text=f"🎵 PCM 16 kHz / {self._calculate_bitrate()} kbps", 
                 font=('Arial', 10, 'bold'), foreground='#4CAF50').pack()
        
        # Индикатор качества
        self.quality_indicator = ttk.Progressbar(main_frame, length=300, mode='determinate')
        self.quality_indicator.pack(pady=5)
        self.quality_indicator['value'] = 100
        
        # Статистика
        self.stats_frame = ttk.LabelFrame(main_frame, text="Статистика")
        self.stats_frame.pack(fill=tk.X, pady=10)
        
        stats_grid = ttk.Frame(self.stats_frame)
        stats_grid.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(stats_grid, text="Битрейт:").grid(row=0, column=0, sticky='w', padx=5)
        self.bitrate_label = ttk.Label(stats_grid, text="0 kbps", font=('Arial', 9, 'bold'))
        self.bitrate_label.grid(row=0, column=1, sticky='w', padx=5)
        
        ttk.Label(stats_grid, text="Потери:").grid(row=1, column=0, sticky='w', padx=5)
        self.loss_label = ttk.Label(stats_grid, text="0%", font=('Arial', 9, 'bold'))
        self.loss_label.grid(row=1, column=1, sticky='w', padx=5)
        
        ttk.Label(stats_grid, text="Буфер:").grid(row=2, column=0, sticky='w', padx=5)
        self.buffer_label = ttk.Label(stats_grid, text="0 ms", font=('Arial', 9, 'bold'))
        self.buffer_label.grid(row=2, column=1, sticky='w', padx=5)
        
        # Кнопки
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
    
    def _calculate_bitrate(self):
        """Расчет битрейта PCM"""
        # Для 16-bit моно: sample_rate * 16 / 1000
        return (self.sample_rate * 16) // 1000
    
    def accept_call(self):
        """Принять звонок"""
        print("✅ Звонок принят")
        self.call_active = True
        self.call_answered = True
        self.start_time = time.time()
        self.status_label.config(text="🔴 Разговор...")
        
        self.timer_running = True
        self.stats_running = True
        self.update_timer()
        self.update_stats()
        
        self.start_audio()
        
        for widget in self.button_frame.winfo_children():
            widget.destroy()
        
        self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
        self.end_btn.pack()
        
        if self.on_accept:
            self.on_accept()
    
    def reject_call(self):
        """Отклонить звонок"""
        self.cleanup()
        if self.on_reject:
            self.on_reject()
        self.window.destroy()
    
    def end_call(self):
        """Завершить звонок"""
        print("📴 Звонок завершен")
        self.call_active = False
        self.timer_running = False
        self.stats_running = False
        self.should_run = False
        
        if self.on_end:
            self.on_end(self.call_answered)
        
        self.cleanup()
        self.window.destroy()
    
    def call_connected(self):
        """Звонок соединен"""
        print("🔊 Звонок соединен")
        self.call_active = True
        self.call_answered = True
        self.start_time = time.time()
        self.status_label.config(text="🔴 Разговор...")
        
        self.timer_running = True
        self.stats_running = True
        self.update_timer()
        self.update_stats()
        
        self.start_audio()
        
        for widget in self.button_frame.winfo_children():
            widget.destroy()
        
        self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
        self.end_btn.pack()
    
    def update_stats(self):
        """Обновление статистики"""
        if self.stats_running and self.start_time:
            elapsed = time.time() - self.start_time
            
            if elapsed > 0:
                bitrate = (self.bytes_sent * 8) / elapsed / 1000
                self.bitrate_label.config(text=f"{bitrate:.0f} kbps")
                
                total = self.packets_sent + self.packets_received
                if total > 0:
                    loss = (self.packets_lost / total * 100)
                    self.loss_label.config(text=f"{loss:.1f}%")
                    quality = max(0, 100 - loss * 10)
                    self.quality_indicator['value'] = quality
                
                buffer_ms = len(self.jitter_buffer) * self.frame_duration * 1000
                self.buffer_label.config(text=f"{buffer_ms:.0f} ms")
            
            self.window.after(1000, self.update_stats)
    
    def start_audio(self):
        """Запуск аудио потоков (только PCM)"""
        self.is_recording = True
        self.is_playing = True
        self.should_run = True
        self.sequence_number = 0
        
        # Поток записи
        def record_thread():
            try:
                with sd.InputStream(
                    device=self.audio_manager.input_device['id'],
                    channels=self.channels,
                    samplerate=self.sample_rate,
                    dtype=self.dtype,
                    blocksize=self.frame_size
                ) as stream:
                    print(f"🎤 Запись PCM: {self.sample_rate//1000}kHz")
                    while self.is_recording and self.should_run:
                        data, _ = stream.read(self.frame_size)
                        
                        if self.call_active and self.on_audio_send:
                            # PCM без сжатия
                            pcm_bytes = data.tobytes()
                            
                            # Добавляем sequence number
                            seq = self.sequence_number
                            self.sequence_number = (self.sequence_number + 1) % 65535
                            
                            header = seq.to_bytes(2, 'big')
                            packet = header + pcm_bytes
                            
                            packet_b64 = base64.b64encode(packet).decode('utf-8')
                            self.on_audio_send(packet_b64)
                            
                            self.packets_sent += 1
                            self.bytes_sent += len(packet)
                            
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
                    print(f"🔊 Воспроизведение PCM: {self.sample_rate//1000}kHz")
                    while self.is_playing and self.should_run:
                        try:
                            packet_b64 = self.audio_queue.get(timeout=0.01)
                            packet = base64.b64decode(packet_b64)
                            
                            seq = int.from_bytes(packet[:2], 'big')
                            audio_data = packet[2:]
                            
                            if self.last_sequence != -1:
                                expected = (self.last_sequence + 1) % 65535
                                if seq != expected:
                                    lost = (seq - expected) % 65535
                                    self.packets_lost += lost
                            
                            self.last_sequence = seq
                            self.jitter_buffer.append(audio_data)
                            self.packets_received += 1
                            self.bytes_received += len(packet)
                            
                            if len(self.jitter_buffer) >= self.jitter_buffer_target:
                                audio_data = self.jitter_buffer.popleft()
                                
                                # Декодируем PCM (просто конвертируем в numpy array)
                                audio_array = np.frombuffer(audio_data, dtype=self.dtype)
                                stream.write(audio_array)
                                
                        except queue.Empty:
                            continue
                        except Exception as e:
                            print(f"Ошибка воспроизведения: {e}")
                            
            except Exception as e:
                print(f"Ошибка потока: {e}")
        
        threading.Thread(target=record_thread, daemon=True).start()
        threading.Thread(target=play_thread, daemon=True).start()
        print("🎵 Аудио потоки PCM запущены")
    
    def receive_audio(self, packet_b64):
        """Получение аудио"""
        if self.call_active:
            try:
                self.audio_queue.put_nowait(packet_b64)
            except queue.Full:
                pass
    
    def cleanup(self):
        """Очистка"""
        self.is_recording = False
        self.is_playing = False
        self.should_run = False
        
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except:
                pass
        
        self.jitter_buffer.clear()
    
    def update_timer(self):
        """Обновление таймера"""
        if self.timer_running and self.start_time:
            elapsed = int(time.time() - self.start_time)
            minutes = elapsed // 60
            seconds = elapsed % 60
            self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            self.window.after(1000, self.update_timer)
