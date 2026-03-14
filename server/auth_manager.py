import json
import os
import hashlib
import uuid
from datetime import datetime

class AuthManager:
    """Менеджер аутентификации на сервере"""
    
    def __init__(self):
        self.auth_file = 'server/auth_data.json'
        self.sessions = {}  # {session_token: username}
        self.load_auth_data()
    
    def load_auth_data(self):
        """Загрузить данные аутентификации"""
        if os.path.exists(self.auth_file):
            try:
                with open(self.auth_file, 'r', encoding='utf-8') as f:
                    self.auth_data = json.load(f)
                print(f"✅ Загружены данные аутентификации: {len(self.auth_data)} пользователей")
            except Exception as e:
                print(f"❌ Ошибка загрузки auth_data: {e}")
                self.auth_data = {}
        else:
            print("📝 Файл auth_data.json не найден, создаём новый")
            self.auth_data = {}
            self.save_auth_data()
    
    def save_auth_data(self):
        """Сохранить данные аутентификации"""
        os.makedirs('server', exist_ok=True)
        with open(self.auth_file, 'w', encoding='utf-8') as f:
            json.dump(self.auth_data, f, ensure_ascii=False, indent=2)
        print("💾 Данные аутентификации сохранены")
    
    def register(self, username, password, device_id):
        """Регистрация нового пользователя"""
        print(f"\n📝 РЕГИСТРАЦИЯ: {username}")
        print(f"   Device ID: {device_id}")
        
        if username in self.auth_data:
            print(f"❌ Пользователь {username} уже существует")
            return False, "Пользователь уже зарегистрирован"
        
        # Хешируем пароль и устройство
        password_hash = self._hash_password(password)
        device_hash = self._hash_device(device_id)
        
        print(f"   Хеш пароля: {password_hash[:20]}...")
        print(f"   Хеш устройства: {device_hash[:20]}...")
        
        # Создаём запись о пользователе
        self.auth_data[username] = {
            'username': username,
            'password_hash': password_hash,
            'registered_devices': [device_hash],
            'created_at': datetime.now().isoformat(),
            'last_login': None,
            'active_sessions': []
        }
        
        self.save_auth_data()
        print(f"✅ Пользователь {username} зарегистрирован")
        return True, "Регистрация успешна"
    
    def login(self, username, password, device_id):
        """Вход в систему"""
        print(f"\n🔐 ПОПЫТКА ВХОДА: {username}")
        print(f"   Device ID: {device_id}")
        
        # ПРОВЕРКА 1: Существует ли пользователь
        if username not in self.auth_data:
            print(f"❌ Пользователь {username} не найден")
            return False, "Пользователь не найден", None
        
        user = self.auth_data[username]
        print(f"✅ Пользователь найден в базе")
        
        # ПРОВЕРКА 2: Правильный ли пароль
        input_password_hash = self._hash_password(password)
        if input_password_hash != user['password_hash']:
            print(f"❌ Неверный пароль")
            print(f"   Ожидаемый хеш: {user['password_hash'][:20]}...")
            print(f"   Полученный хеш: {input_password_hash[:20]}...")
            return False, "Неверный пароль", None
        
        print(f"✅ Пароль верный")
        
        # ПРОВЕРКА 3: Зарегистрировано ли устройство
        device_hash = self._hash_device(device_id)
        registered_devices = user.get('registered_devices', [])
        
        print(f"   Хеш устройства: {device_hash[:20]}...")
        print(f"   Зарегистрированные устройства ({len(registered_devices)}):")
        for i, dev in enumerate(registered_devices):
            print(f"      {i+1}. {dev[:20]}...")
        
        if device_hash not in registered_devices:
            print(f"❌ УСТРОЙСТВО НЕ ЗАРЕГИСТРИРОВАНО!")
            return False, "Устройство не зарегистрировано. Используйте вкладку 'Добавить устройство'", None
        
        print(f"✅ Устройство подтверждено")
        
        # ПРОВЕРКА 4: Не превышен ли лимит сессий
        if 'active_sessions' not in user:
            user['active_sessions'] = []
        
        # Создаём сессию
        session_token = self._generate_token()
        
        # Добавляем сессию
        user['active_sessions'].append(session_token)
        if len(user['active_sessions']) > 5:
            old_session = user['active_sessions'].pop(0)
            # Удаляем старую сессию из памяти
            for token, uname in list(self.sessions.items()):
                if uname == username and token == old_session:
                    del self.sessions[token]
                    break
        
        # Обновляем время последнего входа
        user['last_login'] = datetime.now().isoformat()
        self.save_auth_data()
        
        # Сохраняем сессию в памяти
        self.sessions[session_token] = username
        print(f"✅ Создана сессия: {session_token[:20]}...")
        
        return True, "Вход выполнен", session_token
    
    def add_device(self, username, password, new_device_id):
        """Добавить новое устройство для пользователя"""
        print(f"\n📱 ДОБАВЛЕНИЕ УСТРОЙСТВА для {username}")
        print(f"   Новый Device ID: {new_device_id}")
        
        if username not in self.auth_data:
            print(f"❌ Пользователь {username} не найден")
            return False, "Пользователь не найден"
        
        user = self.auth_data[username]
        
        # Проверяем пароль
        if user['password_hash'] != self._hash_password(password):
            print(f"❌ Неверный пароль")
            return False, "Неверный пароль"
        
        device_hash = self._hash_device(new_device_id)
        
        if 'registered_devices' not in user:
            user['registered_devices'] = []
        
        if device_hash not in user['registered_devices']:
            user['registered_devices'].append(device_hash)
            self.save_auth_data()
            print(f"✅ Новое устройство добавлено")
            return True, "Устройство успешно добавлено"
        
        print(f"ℹ️ Устройство уже было зарегистрировано")
        return True, "Устройство уже было зарегистрировано"
    
    def validate_session(self, session_token):
        """Проверить действительность сессии"""
        return self.sessions.get(session_token)
    
    def _hash_password(self, password):
        """Хеширование пароля"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def _hash_device(self, device_id):
        """Хеширование идентификатора устройства"""
        return hashlib.sha256(device_id.encode()).hexdigest()
    
    def _generate_token(self):
        """Генерация уникального токена сессии"""
        return hashlib.sha256(f"{uuid.uuid4()}{datetime.now()}".encode()).hexdigest()
