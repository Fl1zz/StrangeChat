import sounddevice as sd
import numpy as np
import os
import pickle
from client.config import SAMPLE_RATE, CHANNELS, DTYPE

class AudioManager:
    """Управление аудио устройствами"""
    
    def __init__(self):
        self.input_device = None
        self.output_device = None
        self.sample_rate = SAMPLE_RATE
        self.input_devices = []
        self.output_devices = []
        
        # === Настройки громкости ===
        self.microphone_volume = 100  # Громкость микрофона (0-200%)
        self.speaker_volume = 100      # Громкость динамиков (0-200%)
        self.call_volume = 100         # Громкость звонка (0-200%)
        
        # Загружаем настройки громкости
        self.load_volume_settings()
        
        self.refresh_devices()
    
    def load_volume_settings(self):
        """Загрузка настроек громкости"""
        try:
            settings_file = 'client_data/volume_settings.dat'
            if os.path.exists(settings_file):
                with open(settings_file, 'rb') as f:
                    settings = pickle.load(f)
                    self.microphone_volume = settings.get('microphone_volume', 100)
                    self.speaker_volume = settings.get('speaker_volume', 100)
                    self.call_volume = settings.get('call_volume', 100)
                    print(f"✅ Настройки громкости загружены: микрофон {self.microphone_volume}%, динамики {self.speaker_volume}%, звонок {self.call_volume}%")
        except Exception as e:
            print(f"Ошибка загрузки настроек громкости: {e}")
    
    def save_volume_settings(self):
        """Сохранение настроек громкости"""
        try:
            os.makedirs('client_data', exist_ok=True)
            settings_file = 'client_data/volume_settings.dat'
            settings = {
                'microphone_volume': self.microphone_volume,
                'speaker_volume': self.speaker_volume,
                'call_volume': self.call_volume
            }
            with open(settings_file, 'wb') as f:
                pickle.dump(settings, f)
            print(f"✅ Настройки громкости сохранены")
        except Exception as e:
            print(f"Ошибка сохранения настроек громкости: {e}")
    
    def apply_microphone_gain(self, audio_data):
        """Применить усиление к микрофону"""
        if self.microphone_volume != 100:
            factor = self.microphone_volume / 100.0
            return (audio_data * factor).astype(np.int16)
        return audio_data
    
    def apply_speaker_gain(self, audio_data):
        """Применить усиление к динамикам"""
        if self.speaker_volume != 100:
            factor = self.speaker_volume / 100.0
            return (audio_data * factor).astype(np.int16)
        return audio_data
    
    def apply_call_gain(self, audio_data):
        """Применить усиление к звонку (громкость собеседника)"""
        if self.call_volume != 100:
            factor = self.call_volume / 100.0
            return (audio_data * factor).astype(np.int16)
        return audio_data
    
    def refresh_devices(self):
        """Получение списка устройств"""
        try:
            devices = sd.query_devices()
            self.input_devices = []
            self.output_devices = []
            
            for i, device in enumerate(devices):
                if device['max_input_channels'] > 0:
                    self.input_devices.append({
                        'id': i,
                        'name': device['name'],
                        'channels': device['max_input_channels'],
                        'rate': int(device['default_samplerate'])
                    })
                if device['max_output_channels'] > 0:
                    self.output_devices.append({
                        'id': i,
                        'name': device['name'],
                        'channels': device['max_output_channels'],
                        'rate': int(device['default_samplerate'])
                    })
            
            if self.input_devices:
                self.input_device = self.input_devices[0]
            if self.output_devices:
                self.output_device = self.output_devices[0]
                
            return True
        except Exception as e:
            print(f"Ошибка получения устройств: {e}")
            return False
    
    def test_microphone(self):
        """Тест микрофона"""
        try:
            duration = 3
            recording = sd.rec(int(duration * self.sample_rate),
                              samplerate=self.sample_rate,
                              channels=CHANNELS,
                              dtype=DTYPE,
                              device=self.input_device['id'])
            sd.wait()
            sd.play(recording, self.sample_rate, device=self.output_device['id'])
            sd.wait()
            return True
        except Exception as e:
            print(f"Ошибка теста: {e}")
            return False
    
    def test_speakers(self):
        """Тест динамиков"""
        try:
            duration = 1
            t = np.linspace(0, duration, int(self.sample_rate * duration))
            wave = 0.3 * np.sin(2 * np.pi * 440 * t)
            sd.play(wave.astype(np.float32), self.sample_rate, device=self.output_device['id'])
            sd.wait()
            return True
        except Exception as e:
            print(f"Ошибка теста: {e}")
            return False
