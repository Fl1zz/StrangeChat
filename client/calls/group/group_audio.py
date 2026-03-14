import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time
from collections import deque

class GroupAudioEngine:
    """Звуковой движок для групповых звонков"""
    
    def __init__(self, username, audio_manager, on_audio_send):
        self.username = username
        self.audio_manager = audio_manager
        self.on_audio_send = on_audio_send
        
        # Параметры звука
        self.sample_rate = 48000
        self.channels = 1
        self.dtype = 'int16'
        self.frame_duration = 0.02
        self.frame_size = int(self.sample_rate * self.frame_duration)
        
        # Настройки
        self.microphone_muted = False
        self.silence_frame = np.zeros(self.frame_size, dtype=np.int16)
        
        # Буферы для каждого участника
        self.audio_queues = {}  # username -> queue
        self.jitter_buffers = {}  # username -> deque
        self.last_sequences = {}  # username -> int
        self.target_buffer_size = 3
        
        # Своя очередь для отправки
        self.sequence_number = 0
        
        # Флаги потоков
        self.is_recording = False
        self.is_playing = False
        self.should_run = True
        self.audio_started = False
        self.stop_event = threading.Event()
    
    def add_participant(self, username):
        """Добавить участника"""
        if username not in self.audio_queues:
            self.audio_queues[username] = queue.Queue(maxsize=50)
            self.jitter_buffers[username] = deque(maxlen=8)
            self.last_sequences[username] = -1
            print(f"🎧 AudioEngine: добавлен участник {username}")
    
    def remove_participant(self, username):
        """Удалить участника"""
        if username in self.audio_queues:
            while not self.audio_queues[username].empty():
                try:
                    self.audio_queues[username].get_nowait()
                except:
                    pass
            del self.audio_queues[username]
        
        if username in self.jitter_buffers:
            del self.jitter_buffers[username]
        if username in self.last_sequences:
            del self.last_sequences[username]
        
        print(f"🎧 AudioEngine: удален участник {username}")
    
    def start(self):
        """Запустить аудио потоки"""
        if self.audio_started:
            print("⚠️ AudioEngine уже запущен")
            return
        
        self.audio_started = True
        self.is_recording = True
        self.is_playing = True
        self.should_run = True
        self.stop_event.clear()
        self.sequence_number = 0
        
        print("🎧 AudioEngine: ЗАПУСК...")
        
        self.record_thread = threading.Thread(target=self._record_thread, daemon=True)
        self.play_thread = threading.Thread(target=self._play_thread, daemon=True)
        
        self.record_thread.start()
        self.play_thread.start()
        
        print("🎧 AudioEngine: ЗАПУЩЕН")
    
    def stop(self):
        """Остановить аудио потоки"""
        print("🎧 AudioEngine: остановка...")
        self.is_recording = False
        self.is_playing = False
        self.should_run = False
        self.stop_event.set()
        self.audio_started = False
    
    def _record_thread(self):
        """Поток записи с микрофона"""
        try:
            device_id = self.audio_manager.input_device['id']
            device_name = self.audio_manager.input_device['name']
            print(f"🎤 Запись: устройство {device_id} - {device_name}")
            
            with sd.InputStream(
                device=device_id,
                channels=self.channels,
                samplerate=self.sample_rate,
                dtype=self.dtype,
                blocksize=self.frame_size,
                latency='low'
            ) as stream:
                print("🎤 Запись: ПОТОК ЗАПУЩЕН")
                frame_count = 0
                
                while self.is_recording and not self.stop_event.is_set():
                    data, _ = stream.read(self.frame_size)
                    audio_flat = data.flatten()
                    frame_count += 1
                    
                    if frame_count % 50 == 0:
                        volume = np.abs(audio_flat).mean()
                        print(f"🎤 Запись: фрейм {frame_count}, громкость {volume:.1f}")
                    
                    if self.on_audio_send:
                        if self.microphone_muted:
                            pcm_bytes = self.silence_frame.tobytes()
                        else:
                            pcm_bytes = audio_flat.tobytes()
                        
                        seq = self.sequence_number
                        self.sequence_number = (self.sequence_number + 1) % 65535
                        header = seq.to_bytes(2, 'big')
                        packet = header + pcm_bytes
                        
                        self.on_audio_send(base64.b64encode(packet).decode())
                        
        except Exception as e:
            print(f"❌ Ошибка записи: {e}")
            import traceback
            traceback.print_exc()
    
    def _play_thread(self):
        """Поток воспроизведения со смешиванием"""
        try:
            device_id = self.audio_manager.output_device['id']
            device_name = self.audio_manager.output_device['name']
            print(f"🔊 Воспроизведение: устройство {device_id} - {device_name}")
            
            with sd.OutputStream(
                device=device_id,
                channels=self.channels,
                samplerate=self.sample_rate,
                dtype=self.dtype,
                latency='low'
            ) as stream:
                print("🔊 Воспроизведение: ПОТОК ЗАПУЩЕН")
                
                while self.is_playing and not self.stop_event.is_set():
                    # Собираем входящие пакеты
                    packets_received = 0
                    for username, q in list(self.audio_queues.items()):
                        if username == self.username:
                            continue
                        try:
                            packet_b64 = q.get_nowait()
                            packets_received += 1
                            
                            packet = base64.b64decode(packet_b64)
                            seq = int.from_bytes(packet[:2], 'big')
                            audio_data = packet[2:]
                            
                            if username in self.last_sequences and self.last_sequences[username] != -1:
                                expected = (self.last_sequences[username] + 1) % 65535
                                if seq != expected:
                                    lost = (seq - expected) % 65535
                                    if lost < 100:
                                        print(f"📉 Потеряно {lost} пакетов от {username}")
                            
                            self.last_sequences[username] = seq
                            audio_array = np.frombuffer(audio_data, dtype=np.int16)
                            
                            if username in self.jitter_buffers:
                                self.jitter_buffers[username].append(audio_array)
                            
                        except queue.Empty:
                            continue
                        except Exception as e:
                            print(f"❌ Ошибка обработки пакета от {username}: {e}")
                    
                    if packets_received > 0:
                        print(f"📥 Получено {packets_received} пакетов")
                    
                    # Смешиваем аудио
                    mix_buffer = np.zeros(self.frame_size, dtype=np.float32)
                    active_speakers = 0
                    
                    for username, buffer in list(self.jitter_buffers.items()):
                        if username == self.username:
                            continue
                        if buffer and len(buffer) >= self.target_buffer_size:
                            frame = buffer.popleft()
                            mix_buffer += frame.astype(np.float32)
                            active_speakers += 1
                    
                    if active_speakers > 0:
                        mix_buffer = mix_buffer / active_speakers
                        mix_buffer = np.clip(mix_buffer, -32768, 32767)
                        stream.write(mix_buffer.astype(np.int16))
                        print(f"🔊 Воспроизведено {active_speakers} голосов")
                    else:
                        stream.write(self.silence_frame)
                    
                    time.sleep(0.001)
                    
        except Exception as e:
            print(f"❌ Ошибка воспроизведения: {e}")
            import traceback
            traceback.print_exc()
    
    def receive_audio(self, from_user, packet_b64):
        """Получение аудио от участника"""
        if from_user in self.audio_queues:
            try:
                self.audio_queues[from_user].put_nowait(packet_b64)
            except queue.Full:
                try:
                    while not self.audio_queues[from_user].empty():
                        self.audio_queues[from_user].get_nowait()
                    self.audio_queues[from_user].put_nowait(packet_b64)
                except:
                    pass
    
    def toggle_mute(self):
        """Переключить mute"""
        self.microphone_muted = not self.microphone_muted
        return self.microphone_muted
    
    def cleanup(self):
        """Очистка ресурсов"""
        self.stop()
        for q in self.audio_queues.values():
            while not q.empty():
                try:
                    q.get_nowait()
                except:
                    pass
        for b in self.jitter_buffers.values():
            b.clear()
        self.audio_queues.clear()
        self.jitter_buffers.clear()
        self.last_sequences.clear()
