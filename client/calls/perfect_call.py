import tkinter as tk
from tkinter import ttk
import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time
from collections import deque

class PerfectCallWindow:
    """Простое окно звонка с высоким качеством"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, is_caller=False, call_id=None, 
                 on_accept=None, on_reject=None, on_end=None, on_audio_send=None, network=None):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Звонок с {username}")
        self.window.geometry("400x500")
        self.window.resizable(False, False)
        
        self.username = username
        self.audio_manager = audio_manager
        self.ui_settings = ui_settings
        self.is_caller = is_caller
        self.call_id = call_id
        self.on_accept = on_accept
        self.on_reject = on_reject
        self.on_end = on_end
        self.on_audio_send = on_audio_send
        self.network = network
        self.call_active = False
        self.call_answered = False
        self.is_closing = False  # <-- ВАЖНО: добавляем этот атрибут
        
        # Уведомляем NetworkManager о начале звонка
        if self.network:
            self.network.set_in_call(True)
            print("📞 Уведомление NetworkManager: начало звонка")
        
        # === ПАРАМЕТРЫ ВЫСОКОГО КАЧЕСТВА ===
        self.sample_rate = 48000
        self.channels = 1
        self.dtype = 'int16'
        self.frame_duration = 0.02
        self.frame_size = int(self.sample_rate * self.frame_duration)
        
        # === НАСТРОЙКИ ===
        self.microphone_muted = False
        self.silence_frame = np.zeros(self.frame_size, dtype=np.int16)
        
        # === JITTER BUFFER ===
        self.jitter_buffer = deque(maxlen=8)
        self.target_buffer_size = 3
        
        # === СЕТЕВЫЕ ПАРАМЕТРЫ ===
        self.sequence_number = 0
        self.last_sequence = -1
        self.packets_lost = 0
        self.packets_received_total = 0
        self.packets_sent_total = 0
        self.audio_started = False
        
        # === ОЧЕРЕДИ ===
        self.audio_queue = queue.Queue(maxsize=30)
        
        # === СТАТИСТИКА ===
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
        ttk.Label(main_frame, text="🎵 Высокое качество 48 kHz", 
                 font=('Arial', 11, 'bold'), foreground='#4CAF50').pack()
        
        # КНОПКА MUTE
        mute_frame = ttk.Frame(main_frame)
        mute_frame.pack(pady=10)
        
        self.mute_btn = tk.Button(mute_frame, text="🔊 Микрофон ВКЛ", 
                                   font=('Arial', 12, 'bold'),
                                   bg='#4CAF50', fg='white',
                                   width=20, height=1,
                                   command=self.toggle_mute)
        self.mute_btn.pack()
        
        # VU-метр
        self.vu_frame = ttk.LabelFrame(main_frame, text="Громкость микрофона")
        self.vu_frame.pack(fill=tk.X, pady=5)
        
        self.vu_progress = ttk.Progressbar(self.vu_frame, length=300, mode='determinate')
        self.vu_progress.pack(pady=5)
        self.vu_progress['maximum'] = 100
        
        # Статистика
        stats_frame = ttk.Frame(main_frame)
        stats_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(stats_frame, text="📊 Буфер:").pack(side=tk.LEFT)
        self.buffer_label = ttk.Label(stats_frame, text="0 ms", font=('Arial', 9, 'bold'))
        self.buffer_label.pack(side=tk.LEFT, padx=5)
        
        ttk.Label(stats_frame, text="📉 Потери:").pack(side=tk.LEFT, padx=(20, 0))
        self.loss_label = ttk.Label(stats_frame, text="0%", font=('Arial', 9, 'bold'))
        self.loss_label.pack(side=tk.LEFT, padx=5)
        
        # Кнопки
        self.button_frame = ttk.Frame(main_frame)
        self.button_frame.pack(pady=10)
        
        if self.is_caller:
            self.status_label.config(text=f"📞 Звоним {self.username}...")
            self.end_btn = ttk.Button(self.button_frame, text="Завершить", command=self.end_call, width=20)
            self.end_btn.pack()
        else:
            self.status_label.config(text=f"📞 {self.username} звонит...")
            
            btn_frame = ttk.Frame(self.button_frame)
            btn_frame.pack()
            
            self.accept_btn = ttk.Button(btn_frame, text="✅ Ответить", 
                                        command=self.accept_call,
                                        width=12)
            self.accept_btn.pack(side=tk.LEFT, padx=5)
            
            self.reject_btn = ttk.Button(btn_frame, text="❌ Отклонить", 
                                        command=self.reject_call,
                                        width=12)
            self.reject_btn.pack(side=tk.RIGHT, padx=5)
    
    def toggle_mute(self):
        """Включить/отключить микрофон"""
        if self.is_closing:
            return
        self.microphone_muted = not self.microphone_muted
        if self.microphone_muted:
            self.mute_btn.config(text="🔇 Микрофон ВЫКЛ", bg='#f44336')
        else:
            self.mute_btn.config(text="🔊 Микрофон ВКЛ", bg='#4CAF50')
    
    def update_vu_meter(self, audio_data):
        """Обновление VU-метра"""
        if self.is_closing:
            return
        
        try:
            if not self.window.winfo_exists():
                return
                
            if not self.microphone_muted:
                volume = np.abs(audio_data).mean() / 32768 * 100
                volume = min(volume * 2, 100)
                
                if hasattr(self, 'vu_progress') and self.vu_progress.winfo_exists():
                    self.vu_progress['value'] = volume
            else:
                if hasattr(self, 'vu_progress') and self.vu_progress.winfo_exists():
                    self.vu_progress['value'] = 0
        except:
            pass
    
    def safe_update_vu(self, audio_data):
        """Безопасное обновление VU-метра"""
        if self.is_closing:
            return
        try:
            if self.window.winfo_exists():
                self.update_vu_meter(audio_data)
        except:
            pass
    
    def accept_call(self):
        """Принять звонок"""
        if self.is_closing:
            return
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
        if self.is_closing:
            return
        self.cleanup()
        if self.on_reject:
            self.on_reject()
        self.window.destroy()
    
    def end_call(self):
        """Завершить звонок"""
        if self.is_closing:
            return
            
        print("📴 Звонок завершен")
        self.is_closing = True
        self.call_active = False
        self.timer_running = False
        self.stats_running = False
        self.should_run = False
        self.is_recording = False
        self.is_playing = False
        
        # Уведомляем NetworkManager о завершении звонка
        if self.network:
            self.network.set_in_call(False)
            print("📞 Уведомление NetworkManager: завершение звонка")
        
        if self.on_end:
            self.on_end(self.call_answered)
        
        self.cleanup()
        
        try:
            self.window.destroy()
        except:
            pass
    
    def call_connected(self):
        """Звонок соединен"""
        if self.is_closing:
            return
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
        if self.audio_started or self.is_closing:
            return
        self.audio_started = True
        
        self.is_recording = True
        self.is_playing = True
        self.should_run = True
        self.sequence_number = 0
        self.last_sequence = -1
        
        # Запускаем потоки
        self.record_thread = threading.Thread(target=self._record_thread, daemon=True)
        self.play_thread = threading.Thread(target=self._play_thread, daemon=True)
        
        self.record_thread.start()
        self.play_thread.start()
        print("🎵 Звук 48kHz запущен")
    
    def _record_thread(self):
        """Поток записи с микрофона"""
        try:
            with sd.InputStream(
                device=self.audio_manager.input_device['id'],
                channels=self.channels,
                samplerate=self.sample_rate,
                dtype=self.dtype,
                blocksize=self.frame_size,
                latency='low'
            ) as stream:
                print(f"🎤 Запись: 48kHz")
                while self.is_recording and self.should_run and not self.is_closing:
                    try:
                        data, _ = stream.read(self.frame_size)
                        audio_flat = data.flatten()
                        
                        # Безопасное обновление VU-метра
                        if not self.is_closing and self.window.winfo_exists():
                            self.window.after(0, lambda d=audio_flat: self.safe_update_vu(d))
                        
                        if self.call_active and self.on_audio_send and not self.is_closing:
                            if self.microphone_muted:
                                pcm_bytes = self.silence_frame.tobytes()
                            else:
                                pcm_bytes = audio_flat.tobytes()
                            
                            seq = self.sequence_number
                            self.sequence_number = (self.sequence_number + 1) % 65535
                            header = seq.to_bytes(2, 'big')
                            packet = header + pcm_bytes
                            
                            packet_b64 = base64.b64encode(packet).decode('utf-8')
                            self.on_audio_send(packet_b64)
                            
                            self.packets_sent_total += 1
                            self.bytes_sent += len(packet)
                            
                    except Exception as e:
                        if not self.is_closing:
                            print(f"Ошибка в цикле записи: {e}")
                        break
                            
        except Exception as e:
            if not self.is_closing:
                print(f"Ошибка записи: {e}")
        finally:
            print("🎤 Поток записи завершен")
    
    def _play_thread(self):
        """Поток воспроизведения"""
        try:
            with sd.OutputStream(
                device=self.audio_manager.output_device['id'],
                channels=self.channels,
                samplerate=self.sample_rate,
                dtype=self.dtype,
                latency='low'
            ) as stream:
                print(f"🔊 Воспроизведение: 48kHz")
                
                while self.is_playing and self.should_run and not self.is_closing:
                    try:
                        packet_b64 = self.audio_queue.get(timeout=0.01)
                        packet = base64.b64decode(packet_b64)
                        
                        seq = int.from_bytes(packet[:2], 'big')
                        audio_data = packet[2:]
                        
                        if self.last_sequence != -1:
                            expected = (self.last_sequence + 1) % 65535
                            if seq != expected:
                                lost = (seq - expected) % 65535
                                if lost < 100:
                                    self.packets_lost += lost
                        
                        self.last_sequence = seq
                        
                        audio_array = np.frombuffer(audio_data, dtype=self.dtype)
                        self.jitter_buffer.append(audio_array)
                        self.packets_received_total += 1
                        self.bytes_received += len(packet)
                        
                        if len(self.jitter_buffer) >= self.target_buffer_size:
                            audio_data = self.jitter_buffer.popleft()
                            stream.write(audio_data)
                            
                    except queue.Empty:
                        if len(self.jitter_buffer) < self.target_buffer_size:
                            stream.write(self.silence_frame)
                        continue
                    except Exception as e:
                        if not self.is_closing:
                            print(f"Ошибка воспроизведения: {e}")
                        stream.write(self.silence_frame)
                            
        except Exception as e:
            if not self.is_closing:
                print(f"Ошибка потока: {e}")
        finally:
            print("🔊 Поток воспроизведения завершен")
    
    def update_stats(self):
        """Обновление статистики"""
        if self.stats_running and self.start_time and not self.is_closing:
            elapsed = time.time() - self.start_time
            
            if elapsed > 0:
                buffer_size = len(self.jitter_buffer)
                buffer_ms = buffer_size * self.frame_duration * 1000
                
                try:
                    if self.window.winfo_exists():
                        self.buffer_label.config(text=f"{buffer_ms:.0f} ms")
                        
                        total = self.packets_sent_total + self.packets_received_total
                        if total > 0:
                            loss_rate = (self.packets_lost / total * 100)
                            self.loss_label.config(text=f"{loss_rate:.1f}%")
                except:
                    pass
            
            if not self.is_closing and self.window.winfo_exists():
                self.window.after(1000, self.update_stats)
    
    def receive_audio(self, packet_b64):
        """Получение аудио"""
        if self.call_active and not self.is_closing:
            try:
                self.audio_queue.put_nowait(packet_b64)
            except queue.Full:
                pass
    
    def cleanup(self):
        """Очистка ресурсов"""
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
        if self.timer_running and self.start_time and not self.is_closing:
            elapsed = int(time.time() - self.start_time)
            minutes = elapsed // 60
            seconds = elapsed % 60
            
            try:
                if self.window.winfo_exists():
                    self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")
            except:
                pass
            
            if not self.is_closing and self.window.winfo_exists():
                self.window.after(1000, self.update_timer)
