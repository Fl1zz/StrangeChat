import threading
import queue
import numpy as np
import sounddevice as sd
import base64
import time

class AudioStream:
    """Класс для управления аудиопотоком"""
    
    def __init__(self, input_device=None, output_device=None, sample_rate=16000):
        self.input_device = input_device
        self.output_device = output_device
        self.sample_rate = sample_rate
        self.channels = 1
        self.dtype = 'int16'
        self.chunk_duration = 0.05  # 50ms чанки
        self.chunk_size = int(sample_rate * self.chunk_duration)
        
        # Очереди
        self.receive_queue = queue.Queue(maxsize=20)
        
        # Потоки
        self.recording_thread = None
        self.playing_thread = None
        self.is_recording = False
        self.is_playing = False
        
        # Статистика
        self.packets_sent = 0
        self.packets_received = 0
        
        # Для записи
        self.recording_callback = None
        
    def start_recording(self, callback):
        """Запуск записи с микрофона"""
        if self.is_recording:
            return
            
        self.is_recording = True
        self.recording_callback = callback
        
        def record_thread():
            try:
                with sd.InputStream(
                    device=self.input_device['id'],
                    channels=self.channels,
                    samplerate=self.sample_rate,
                    dtype=self.dtype,
                    blocksize=self.chunk_size,
                    latency='low'
                ) as stream:
                    print(f"🎤 Запись запущена")
                    
                    while self.is_recording:
                        data, overflowed = stream.read(self.chunk_size)
                        if not overflowed and self.recording_callback:
                            # Конвертируем в байты и отправляем
                            audio_bytes = data.tobytes()
                            self.recording_callback(audio_bytes)
                            self.packets_sent += 1
                            
            except Exception as e:
                print(f"❌ Ошибка записи: {e}")
                self.is_recording = False
        
        self.recording_thread = threading.Thread(target=record_thread, daemon=True)
        self.recording_thread.start()
    
    def stop_recording(self):
        """Остановка записи"""
        self.is_recording = False
        if self.recording_thread:
            self.recording_thread.join(timeout=1)
    
    def start_playing(self):
        """Запуск воспроизведения"""
        if self.is_playing:
            return
            
        self.is_playing = True
        
        def play_thread():
            try:
                with sd.OutputStream(
                    device=self.output_device['id'],
                    channels=self.channels,
                    samplerate=self.sample_rate,
                    dtype=self.dtype,
                    latency='low'
                ) as stream:
                    print(f"🔊 Воспроизведение запущено")
                    
                    while self.is_playing:
                        try:
                            # Получаем данные из очереди
                            audio_bytes = self.receive_queue.get(timeout=0.1)
                            
                            # Конвертируем в numpy array
                            audio_data = np.frombuffer(audio_bytes, dtype=self.dtype)
                            
                            # Нормализация громкости
                            max_val = np.max(np.abs(audio_data))
                            if max_val > 0:
                                # Усиливаем тихий звук, но не искажаем
                                gain = min(2.0, 10000 / max_val)
                                audio_data = (audio_data * gain).astype(self.dtype)
                            
                            # Воспроизводим
                            stream.write(audio_data)
                            self.packets_received += 1
                            
                        except queue.Empty:
                            # Если нет данных, ничего не делаем
                            pass
                        except Exception as e:
                            print(f"❌ Ошибка воспроизведения: {e}")
                            
            except Exception as e:
                print(f"❌ Ошибка потока воспроизведения: {e}")
            finally:
                print("🔊 Воспроизведение остановлено")
        
        self.playing_thread = threading.Thread(target=play_thread, daemon=True)
        self.playing_thread.start()
    
    def stop_playing(self):
        """Остановка воспроизведения"""
        self.is_playing = False
        if self.playing_thread:
            self.playing_thread.join(timeout=1)
    
    def add_to_receive_queue(self, audio_bytes):
        """Добавление полученных данных в очередь воспроизведения"""
        if not self.is_playing:
            return
            
        try:
            # Если очередь переполнена, очищаем её
            if self.receive_queue.qsize() >= 15:
                self.clear_receive_queue()
            self.receive_queue.put_nowait(audio_bytes)
        except queue.Full:
            pass
    
    def clear_receive_queue(self):
        """Очистка очереди приёма"""
        while not self.receive_queue.empty():
            try:
                self.receive_queue.get_nowait()
            except:
                pass
    
    def get_stats(self):
        """Получение статистики"""
        return {
            'sent_packets': self.packets_sent,
            'received_packets': self.packets_received,
            'receive_queue_size': self.receive_queue.qsize()
        }
    
    def cleanup(self):
        """Полная очистка ресурсов"""
        self.stop_recording()
        self.stop_playing()
        self.clear_receive_queue()
        self.packets_sent = 0
        self.packets_received = 0
