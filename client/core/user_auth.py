import os
import json
import hashlib
from datetime import datetime

class UserAuth:
    """Управление регистрацией и авторизацией пользователей"""
    
    def __init__(self):
        self.users_dir = 'client_data/users'
        self.current_user = None
        self._create_dirs()
    
    def _create_dirs(self):
        """Создание необходимых папок"""
        os.makedirs(self.users_dir, exist_ok=True)
        os.makedirs('client_data/settings', exist_ok=True)
        os.makedirs('client_data/history', exist_ok=True)
    
    def _hash_password(self, password):
        """Хеширование пароля"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def register(self, username, password):
        """Регистрация нового пользователя"""
        user_file = os.path.join(self.users_dir, f"{username}.json")
        
        # Проверяем, существует ли уже пользователь
        if os.path.exists(user_file):
            return False, "Пользователь с таким именем уже существует"
        
        # Проверка на недопустимые символы
        if any(c in username for c in ['/', '\\', ':', '*', '?', '"', '<', '>', '|']):
            return False, "Имя содержит недопустимые символы"
        
        # Создаем данные пользователя
        user_data = {
            'username': username,
            'password_hash': self._hash_password(password),
            'created_at': datetime.now().isoformat(),
            'last_login': None
        }
        
        # Сохраняем
        with open(user_file, 'w', encoding='utf-8') as f:
            json.dump(user_data, f, ensure_ascii=False, indent=2)
        
        return True, "Регистрация успешна"
    
    def login(self, username, password):
        """Вход в систему"""
        user_file = os.path.join(self.users_dir, f"{username}.json")
        
        if not os.path.exists(user_file):
            return False, "Пользователь не найден"
        
        try:
            with open(user_file, 'r', encoding='utf-8') as f:
                user_data = json.load(f)
            
            # Проверяем пароль
            if user_data['password_hash'] != self._hash_password(password):
                return False, "Неверный пароль"
            
            # Обновляем время последнего входа
            user_data['last_login'] = datetime.now().isoformat()
            with open(user_file, 'w', encoding='utf-8') as f:
                json.dump(user_data, f, ensure_ascii=False, indent=2)
            
            self.current_user = username
            return True, "Вход выполнен"
            
        except Exception as e:
            return False, f"Ошибка при входе: {e}"
