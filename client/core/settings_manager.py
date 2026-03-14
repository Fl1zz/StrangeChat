import os
import pickle
import json
from datetime import datetime
from client.config import THEMES, FONTS

class SettingsManager:
    """Управление сохранением настроек"""
    
    def __init__(self, username):
        self.username = username
        self.settings_dir = 'client_data/settings'
        os.makedirs(self.settings_dir, exist_ok=True)
    
    def _get_filepath(self, settings_type):
        """Получить путь к файлу настроек"""
        return os.path.join(self.settings_dir, f"{self.username}_{settings_type}.dat")
    
    # ===== НАСТРОЙКИ АУДИО =====
    
    def save_audio_settings(self, audio_manager):
        """Сохранить настройки аудио"""
        filepath = self._get_filepath('audio')
        
        settings = {
            'input_device_id': audio_manager.input_device['id'] if audio_manager.input_device else None,
            'input_device_name': audio_manager.input_device['name'] if audio_manager.input_device else None,
            'output_device_id': audio_manager.output_device['id'] if audio_manager.output_device else None,
            'output_device_name': audio_manager.output_device['name'] if audio_manager.output_device else None,
            'sample_rate': audio_manager.sample_rate,
            'saved_at': datetime.now().isoformat()
        }
        
        try:
            with open(filepath, 'wb') as f:
                pickle.dump(settings, f)
            print(f"✅ Настройки аудио сохранены для {self.username}")
            return True
        except Exception as e:
            print(f"❌ Ошибка сохранения аудио настроек: {e}")
            return False
    
    def load_audio_settings(self, audio_manager):
        """Загрузить настройки аудио"""
        filepath = self._get_filepath('audio')
        
        if not os.path.exists(filepath):
            print(f"ℹ️ Файл настроек аудио не найден для {self.username}")
            return False
        
        try:
            with open(filepath, 'rb') as f:
                settings = pickle.load(f)
            
            # Восстанавливаем устройства по ID или имени
            if settings.get('input_device_id') is not None:
                for device in audio_manager.input_devices:
                    if device['id'] == settings['input_device_id']:
                        audio_manager.input_device = device
                        break
                else:
                    # Если не нашли по ID, ищем по имени
                    for device in audio_manager.input_devices:
                        if device['name'] == settings.get('input_device_name'):
                            audio_manager.input_device = device
                            break
            
            if settings.get('output_device_id') is not None:
                for device in audio_manager.output_devices:
                    if device['id'] == settings['output_device_id']:
                        audio_manager.output_device = device
                        break
                else:
                    # Если не нашли по ID, ищем по имени
                    for device in audio_manager.output_devices:
                        if device['name'] == settings.get('output_device_name'):
                            audio_manager.output_device = device
                            break
            
            audio_manager.sample_rate = settings.get('sample_rate', 48000)
            
            print(f"✅ Настройки аудио загружены для {self.username}")
            return True
            
        except Exception as e:
            print(f"❌ Ошибка загрузки аудио настроек: {e}")
            return False
    
    # ===== НАСТРОЙКИ ЧАТА =====
    
    def save_chat_settings(self, ui_settings):
        """Сохранить настройки интерфейса чата"""
        filepath = self._get_filepath('chat')
        
        # Получаем имя шрифта
        font_name = "Средний"
        for name, font in FONTS.items():
            if font == ui_settings.main_font:
                font_name = name
                break
        
        settings = {
            'theme': ui_settings.theme,
            'font_name': font_name,
            'chat_width': ui_settings.chat_width,
            'show_timestamps': ui_settings.show_timestamps,
            'auto_scroll': ui_settings.auto_scroll,
            'message_align': ui_settings.message_align,
            'message_spacing': ui_settings.message_spacing,
            'saved_at': datetime.now().isoformat()
        }
        
        try:
            with open(filepath, 'wb') as f:
                pickle.dump(settings, f)
            print(f"✅ Настройки чата сохранены для {self.username}")
            return True
        except Exception as e:
            print(f"❌ Ошибка сохранения настроек чата: {e}")
            return False
    
    def load_chat_settings(self, ui_settings):
        """Загрузить настройки интерфейса чата"""
        filepath = self._get_filepath('chat')
        
        if not os.path.exists(filepath):
            print(f"ℹ️ Файл настроек чата не найден для {self.username}")
            return False
        
        try:
            with open(filepath, 'rb') as f:
                settings = pickle.load(f)
            
            ui_settings.theme = settings.get('theme', ui_settings.theme)
            ui_settings.chat_width = settings.get('chat_width', ui_settings.chat_width)
            ui_settings.show_timestamps = settings.get('show_timestamps', ui_settings.show_timestamps)
            ui_settings.auto_scroll = settings.get('auto_scroll', ui_settings.auto_scroll)
            ui_settings.message_align = settings.get('message_align', ui_settings.message_align)
            ui_settings.message_spacing = settings.get('message_spacing', ui_settings.message_spacing)
            
            # Обновляем цвета для темы
            from client.config import THEMES
            ui_settings.colors = THEMES[ui_settings.theme].copy()
            
            # Восстанавливаем шрифт
            font_name = settings.get('font_name', 'Средний')
            if font_name in FONTS:
                ui_settings.main_font = FONTS[font_name]
                ui_settings.bold_font = (ui_settings.main_font[0], ui_settings.main_font[1], 'bold')
                ui_settings.small_font = (ui_settings.main_font[0], ui_settings.main_font[1]-2)
            
            print(f"✅ Настройки чата загружены для {self.username}")
            return True
            
        except Exception as e:
            print(f"❌ Ошибка загрузки настроек чата: {e}")
            return False
