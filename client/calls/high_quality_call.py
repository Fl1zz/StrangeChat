import tkinter as tk
from tkinter import ttk
import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time
from collections import deque

class HighQualityCallWindow:
    """Окно звонка с высоким качеством звука"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, is_caller=False, call_id=None, 
                 on_accept=None, on_reject=None, on_end=None, on_audio_send=None):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Звонок с {username}")
        self.window.geometry("400x400")
        self.window.resizable(False, False)
        self.window.configure(bg=ui_settings.colors['bg'])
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
        
        # === ВЫСОКОКАЧЕСТВЕННЫЕ ПАРАМЕТРЫ ===
        self.sample_rate = 48000  # 48 kHz студийное качество
        self.channels = 1
        self.dtype = 'int16'
        self.frame_duration = 0.01  # 10ms фреймы
        self.frame_size = int(self.sample_rate * self.frame_duration)  # 960 сэмплов
        self.bitrate = self.sample_rate * 2000 / 1000  # 16/1000 768 kbps
        
        # === JITTER БУФЕР ===
        self.jitter_buffer = deque(maxlen=15)  # буфер
        self.jitter_target = 5  # целевой буфер
        self.sequence_number = 0
        self.last_sequence = -1
        self.packets_lost = 0
        
        # === ОЧЕРЕДИ ===
        self.audio_queue = queue.Queue(maxsize=20)
        
        # === СТАТИСТИКА ===
        self.packets_sent = 0
        self.packets_received = 0
        self.bytes_sent = 0
        self.bytes_received = 0
        self.start_time = None
        
        # === ФЛАГИ ===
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
        
        # Статус
        self.status_label = ttk.Label(main_frame, text="", font=('Arial', 14, 'bold'))
        self.status_label.pack(pady=10)
        
        # Таймер
        self.timer_label = ttk.Label(main_frame, text="00:00", font=('Arial', 28, 'bold'))
        self.timer_label.pack(pady=5)
        
        # Информация о качестве
        quality_frame = ttk.Frame(main_frame)
        quality_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(quality_frame, text=f"🎵 {self.sample_rate//1000} kHz / {int(self.bitrate)} kbps", 
                 font=('Arial', 10, 'bold'), foreground='#4CAF50').pack()
        
        # Индикатор уровня сигнала
        self.vu_meter = ttk.Progressbar(main_frame, length=300, mode='determinate')
        self.vu_meter.pack(pady=5)
        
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
    
    def update_vu_meter(self, audio_data):
        """Обновление индикатора громкости"""
        if hasattr(self, 'vu_meter'):
            volume = np.abs(audio_data).mean() / 32768 * 100
            self.vu_meter['value'] = min(volume, 100)
    
    def update_stats(self):
        """Обновление статистики"""
        if self.stats_running and self.start_time:
            elapsed = time.time() - self.start_time
            
            if elapsed > 0:
                # Битрейт
                bitrate = (self.bytes_sent * 8) / elapsed / 1000
                self.bitrate_label.config(text=f"{bitrate:.0f} kbps")
                
                # Потери
                total = self.packets_sent + self.packets_received
                if total > 0:
                    loss = (self.packets_lost / total * 100)
                    self.loss_label.config(text=f"{loss:.1f}%")
                
                # Буфер
                buffer_ms = len(self.jitter_buffer) * self.frame_duration * 1000
                self.buffer_label.config(text=f"{buffer_ms:.0f} ms")
            
            self.window.after(1000, self.update_stats)
    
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
    
    def start_audio(self):
        """Запуск аудио потоков"""
        self.is_recording = True
        self.is_playing = True
        self.should_run = True
        self.sequence_number = 0
        self.last_sequence = -1
        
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
                    print(f"🎤 Запись: {self.sample_rate//1000}kHz")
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
                            
                            # Отправляем
                            packet_b64 = base64.b64encode(packet).decode('utf-8')
                            self.on_audio_send(packet_b64)
                            
                            self.packets_sent += 1
                            self.bytes_sent += len(packet)
                            
                            # Обновляем VU метр
                            self.window.after(0, lambda d=data: self.update_vu_meter(d.flatten()))
                            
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
                    print(f"🔊 Воспроизведение: {self.sample_rate//1000}kHz")
                    while self.is_playing and self.should_run:
                        try:
                            packet_b64 = self.audio_queue.get(timeout=0.01)
                            packet = base64.b64decode(packet_b64)
                            
                            seq = int.from_bytes(packet[:2], 'big')
                            audio_data = packet[2:]
                            
                            # Проверка на потери
                            if self.last_sequence != -1:
                                expected = (self.last_sequence + 1) % 65535
                                if seq != expected:
                                    lost = (seq - expected) % 65535
                                    self.packets_lost += lost
                            
                            self.last_sequence = seq
                            
                            # Добавляем в jitter буфер
                            self.jitter_buffer.append(audio_data)
                            self.packets_received += 1
                            self.bytes_received += len(packet)
                            
                            # Воспроизводим когда буфер достаточен
                            if len(self.jitter_buffer) >= self.jitter_target:
                                audio_data = self.jitter_buffer.popleft()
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
        print(f"🎵 HD звонок: 48kHz, битрейт {int(self.bitrate)} kbps")
    
    def receive_audio(self, packet_b64):
        """Получение аудио"""
        if self.call_active:
            try:
                if self.audio_queue.qsize() < 15:
                    self.audio_queue.put_nowait(packet_b64)
            except:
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
        
        # Итоговая статистика
        if self.start_time:
            elapsed = time.time() - self.start_time
            if elapsed > 0:
                avg_bitrate = (self.bytes_sent * 8) / elapsed / 1000
                print(f"📊 Средний битрейт: {avg_bitrate:.0f} kbps")
                print(f"📦 Отправлено: {self.packets_sent} пакетов")
                print(f"📥 Получено: {self.packets_received} пакетов")
                if self.packets_lost > 0:
                    print(f"⚠️ Потеряно: {self.packets_lost} пакетов")
    
    def update_timer(self):
        """Обновление таймера"""
        if self.timer_running and self.start_time:
            elapsed = int(time.time() - self.start_time)
            minutes = elapsed // 60
            seconds = elapsed % 60
            self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            self.window.after(1000, self.update_timer)
