import numpy as np
from scipy import signal
import struct

class AudioProcessor:
    """Класс для профессиональной обработки аудио"""
    
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.noise_floor = 100  # Порог шума
        self.silence_threshold = 500  # Порог тишины
        self.agc_target = 30000  # Целевой уровень громкости
        self.last_peak = 0
        
        # Создаем фильтры
        self.create_filters()
    
    def create_filters(self):
        """Создание аудио фильтров"""
        # High-pass фильтр для убирания низких частот (шумов)
        nyquist = self.sample_rate / 2
        self.hp_b, self.hp_a = signal.butter(4, 80 / nyquist, btype='high')
        
        # Low-pass фильтр для убирания высоких частот
        self.lp_b, self.lp_a = signal.butter(4, 3400 / nyquist, btype='low')
        
        # Полосовой фильтр для голоса (80-3400 Hz)
        self.bp_b, self.bp_a = signal.butter(4, [80 / nyquist, 3400 / nyquist], btype='band')
    
    def apply_high_pass_filter(self, data):
        """Убираем низкие частоты (шум)"""
        if len(data) < 100:
            return data
        return signal.filtfilt(self.hp_b, self.hp_a, data.astype(np.float32))
    
    def apply_low_pass_filter(self, data):
        """Убираем высокие частоты"""
        if len(data) < 100:
            return data
        return signal.filtfilt(self.lp_b, self.lp_a, data.astype(np.float32))
    
    def apply_band_pass_filter(self, data):
        """Полосовой фильтр для голоса"""
        if len(data) < 100:
            return data
        return signal.filtfilt(self.bp_b, self.bp_a, data.astype(np.float32))
    
    def noise_gate(self, data):
        """Подавление шума"""
        data_float = data.astype(np.float32)
        mask = np.abs(data_float) > self.noise_floor
        return (data_float * mask).astype(np.int16)
    
    def automatic_gain_control(self, data):
        """Автоматическая регулировка усиления"""
        data_float = data.astype(np.float32)
        
        # Находим пиковое значение
        peak = np.max(np.abs(data_float))
        if peak < self.silence_threshold:
            return data  # Слишком тихо, не усиливаем
        
        # Плавная регулировка усиления
        target_gain = self.agc_target / peak if peak > 0 else 1
        target_gain = min(target_gain, 3.0)  # Ограничиваем максимальное усиление
        
        # Применяем усиление
        amplified = data_float * target_gain
        
        # Мягкое ограничение
        amplified = np.tanh(amplified / 40000) * 32767
        
        return amplified.astype(np.int16)
    
    def dynamic_range_compression(self, data, threshold=0.3, ratio=2.0):
        """Компрессия динамического диапазона"""
        data_float = data.astype(np.float32) / 32767.0
        
        # Компрессия
        mask = np.abs(data_float) > threshold
        data_float[mask] = threshold + (np.abs(data_float[mask]) - threshold) / ratio
        data_float[mask] *= np.sign(data_float[mask])
        
        return (data_float * 32767).astype(np.int16)
    
    def normalize(self, data):
        """Нормализация громкости"""
        data_float = data.astype(np.float32)
        max_val = np.max(np.abs(data_float))
        
        if max_val > 0:
            # Нормализуем до 90% от максимума
            target = 0.9 * 32767
            data_float = data_float * (target / max_val)
        
        return data_float.astype(np.int16)
    
    def remove_clicks(self, data):
        """Убираем щелчки"""
        data_float = data.astype(np.float32)
        
        # Обнаруживаем резкие скачки
        diff = np.abs(np.diff(data_float))
        click_mask = np.where(diff > 10000)[0]
        
        for pos in click_mask:
            if pos > 0 and pos < len(data_float) - 1:
                # Сглаживаем скачок
                data_float[pos] = (data_float[pos-1] + data_float[pos+1]) / 2
        
        return data_float.astype(np.int16)
    
    def deesser(self, data, threshold=0.2):
        """Подавление сибилянтов"""
        data_float = data.astype(np.float32) / 32767.0
        
        # Определяем высокочастотные компоненты
        high_freq = np.abs(np.diff(data_float))
        
        # Подавляем резкие высокочастотные всплески
        mask = high_freq > threshold
        data_float[1:][mask] *= 0.5
        
        return (data_float * 32767).astype(np.int16)
    
    def process_send_audio(self, data):
        """Обработка аудио перед отправкой"""
        # Конвертируем в float для обработки
        data_float = data.astype(np.float32)
        
        # Применяем фильтры
        data_float = self.apply_band_pass_filter(data_float)
        
        # Подавление шума
        data_float = self.noise_gate(data_float.astype(np.int16)).astype(np.float32)
        
        # Убираем щелчки
        data_float = self.remove_clicks(data_float.astype(np.int16)).astype(np.float32)
        
        # Компрессия
        data_int = self.dynamic_range_compression(data_float.astype(np.int16))
        
        # Нормализация
        data_int = self.normalize(data_int)
        
        return data_int
    
    def process_receive_audio(self, data):
        """Обработка полученного аудио"""
        # Конвертируем в float для обработки
        data_float = data.astype(np.float32)
        
        # Применяем фильтры
        data_float = self.apply_band_pass_filter(data_float)
        
        # Убираем щелчки
        data_float = self.remove_clicks(data_float.astype(np.int16)).astype(np.float32)
        
        # Автоматическая регулировка усиления
        data_int = self.automatic_gain_control(data_float.astype(np.int16))
        
        # Подавление сибилянтов
        data_int = self.deesser(data_int)
        
        return data_int


class AudioResampler:
    """Класс для изменения частоты дискретизации"""
    
    @staticmethod
    def resample(data, orig_rate, target_rate):
        """Изменение частоты дискретизации"""
        if orig_rate == target_rate:
            return data
        
        # Вычисляем соотношение
        ratio = target_rate / orig_rate
        new_length = int(len(data) * ratio)
        
        # Простая интерполяция
        indices = np.linspace(0, len(data) - 1, new_length)
        resampled = np.interp(indices, np.arange(len(data)), data)
        
        return resampled.astype(data.dtype)


class VoiceActivityDetector:
    """Детектор голосовой активности"""
    
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.energy_threshold = 1000
        self.min_speech_duration = 0.1  # 100ms
        self.min_silence_duration = 0.3  # 300ms
        self.speech_frames = int(sample_rate * self.min_speech_duration / 320)
        self.silence_frames = int(sample_rate * self.min_silence_duration / 320)
        
        self.speech_counter = 0
        self.silence_counter = 0
        self.is_speech = False
    
    def detect(self, audio_chunk):
        """Определение наличия голоса"""
        # Вычисляем энергию
        energy = np.sqrt(np.mean(audio_chunk.astype(np.float32)**2))
        
        if energy > self.energy_threshold:
            self.speech_counter += 1
            self.silence_counter = 0
            
            if self.speech_counter > self.speech_frames:
                self.is_speech = True
        else:
            self.silence_counter += 1
            self.speech_counter = 0
            
            if self.silence_counter > self.silence_frames:
                self.is_speech = False
        
        return self.is_speech
