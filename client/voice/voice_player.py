import threading
import queue
import time
import numpy as np
import sounddevice as sd
import base64

class VoiceMessagePlayer:
    """Плеер для голосовых сообщений"""
    
    def __init__(self):
        self.playing = False
        self.paused = False
        self.current_position = 0
        self.total_duration = 0
        self.audio_data = None
        self.sample_rate = 16000
        self.play_thread = None
        self.callback_queue = queue.Queue()
        self.on_progress = None
        self.on_complete = None
    
    def play(self, audio_base64, sample_rate=16000, on_progress=None, on_complete=None):
        if self.playing:
            self.stop()
        
        self.on_progress = on_progress
        self.on_complete = on_complete
        
        try:
            audio_bytes = base64.b64decode(audio_base64)
            self.audio_data = np.frombuffer(audio_bytes, dtype=np.int16)
            self.sample_rate = sample_rate
            self.total_duration = len(self.audio_data) / sample_rate
            self.current_position = 0
            self.playing = True
            self.paused = False
            
            self.play_thread = threading.Thread(target=self._play_audio, daemon=True)
            self.play_thread.start()
            
            self.progress_thread = threading.Thread(target=self._update_progress, daemon=True)
            self.progress_thread.start()
            
            return True
        except Exception as e:
            print(f"Ошибка воспроизведения: {e}")
            return False
    
    def _play_audio(self):
        try:
            sd.play(self.audio_data, self.sample_rate)
            sd.wait()
            if self.playing and not self.paused:
                self.callback_queue.put(('complete', None))
        except Exception as e:
            print(f"Ошибка в потоке воспроизведения: {e}")
        finally:
            self.playing = False
    
    def _update_progress(self):
        start_time = time.time()
        while self.playing:
            elapsed = time.time() - start_time
            if elapsed >= self.total_duration:
                break
            if self.on_progress and not self.paused:
                self.on_progress(elapsed, self.total_duration)
            time.sleep(0.1)
        
        try:
            while True:
                callback_type, data = self.callback_queue.get_nowait()
                if callback_type == 'complete' and self.on_complete:
                    self.on_complete()
        except queue.Empty:
            pass
    
    def pause(self):
        if self.playing and not self.paused:
            sd.stop()
            self.paused = True
    
    def resume(self):
        if self.playing and self.paused:
            remaining = self.audio_data[int(self.current_position * self.sample_rate):]
            sd.play(remaining, self.sample_rate)
            self.paused = False
    
    def stop(self):
        self.playing = False
        self.paused = False
        sd.stop()
    
    def seek(self, position):
        if self.audio_data is not None:
            self.current_position = max(0, min(position, self.total_duration))
            sample_pos = int(self.current_position * self.sample_rate)
            remaining = self.audio_data[sample_pos:]
            sd.stop()
            sd.play(remaining, self.sample_rate)
