import uuid
import hashlib
import os
import platform

class DeviceID:
    """Управление уникальным идентификатором устройства"""
    
    def __init__(self):
        self.device_file = 'client_data/device.json'
        self.device_id = self._get_or_create_device_id()
    
    def _get_or_create_device_id(self):
        """Получить существующий или создать новый ID устройства"""
        os.makedirs('client_data', exist_ok=True)
        
        # Пробуем загрузить существующий ID
        if os.path.exists(self.device_file):
            try:
                import json
                with open(self.device_file, 'r') as f:
                    data = json.load(f)
                    return data.get('device_id')
            except:
                pass
        
        # Создаём новый ID на основе характеристик устройства
        device_id = self._generate_device_id()
        
        # Сохраняем
        try:
            import json
            with open(self.device_file, 'w') as f:
                json.dump({'device_id': device_id}, f)
        except:
            pass
        
        return device_id
    
    def _generate_device_id(self):
        """Генерация уникального ID на основе характеристик устройства"""
        # Собираем информацию об устройстве
        system_info = [
            platform.node(),           # Имя компьютера
            platform.processor(),       # Процессор
            platform.system(),          # ОС
            platform.machine(),         # Архитектура
            str(uuid.getnode()),        # MAC-адрес (если доступен)
            os.getenv('COMPUTERNAME', ''),  # Имя компьютера Windows
            os.getenv('USERNAME', '')        # Имя пользователя
        ]
        
        # Объединяем и хешируем
        info_string = '_'.join(filter(None, system_info))
        return hashlib.sha256(info_string.encode()).hexdigest()
    
    def get_id(self):
        """Получить ID устройства"""
        return self.device_id
