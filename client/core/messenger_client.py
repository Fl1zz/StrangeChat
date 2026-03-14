import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import asyncio
import threading
import queue
import os
import json
import hashlib
import math
import time
import base64
from datetime import datetime

from client.core.network import NetworkManager
from client.core.audio_manager import AudioManager
from client.core.user_auth import UserAuth
from client.core.settings_manager import SettingsManager
from client.config import THEMES, FONTS
from client.ui.dialogs import UISettingsDialog, AudioSettingsDialog, HelpWindow, AboutWindow
from client.ui.main_window import MainWindow
from client.messaging.message_status import MessageStatusManager, MessageStatus
from client.voice.voice_recorder import VoiceRecorder
from client.voice.voice_player import VoiceMessagePlayer
from client.media.image_viewer import ImageViewer
from client.media.video_player import VideoPlayer
from client.calls.perfect_call import PerfectCallWindow as CallWindow

class MessengerClient:
    """Основной клиент мессенджера"""
    
    def __init__(self, username, server_ip, ui_settings, server_port=8765, 
                 password=None, device_id=None, session_token=None):
        """
        Инициализация клиента мессенджера
        
        Args:
            username: имя пользователя
            server_ip: IP сервера
            ui_settings: настройки интерфейса
            server_port: порт сервера
            password: пароль (для аутентификации)
            device_id: ID устройства
            session_token: токен сессии (если уже есть)
        """
        self.username = username
        self.password = password  # Сохраняем для аутентификации
        self.device_id = device_id
        self.session_token = session_token
        self.server_ip = server_ip
        self.server_port = server_port
        self.ui_settings = ui_settings
        self.current_chat = None
        self.users = []
        self.messages = {}  # {username: [messages]}
        self.connected = False
        
        # Для хранения всех сообщений (история)
        self.all_messages = {}  # {chat_user: [all_messages]}
        
        # Для пагинации сообщений
        self.messages_per_page = 50
        self.message_offset = {}  # {chat_user: offset}
        self.is_loading_messages = False
        self.has_more_messages = {}  # {chat_user: bool}
        
        # Менеджеры
        self.network = NetworkManager(server_ip, server_port)
        self.audio_manager = AudioManager()
        self.status_manager = MessageStatusManager()
        self.user_auth = UserAuth()
        self.settings_manager = SettingsManager(username)
        
        # Загружаем настройки пользователя
        self._load_user_settings()
        
        # Данные
        self.message_bubbles = {}  # {message_id: widget}
        self.file_transfers = {}
        self.emoji_picker = None
        
        # Для звонков
        self.active_call = None
        self.call_window = None
        self.incoming_call = None
        self.group_call_manager = None
        
        # Создаем папки
        self._create_dirs()
        
        # Загружаем историю
        self._load_all_chat_histories()
        
        # Устанавливаем обработчик сообщений
        self.network.set_message_handler(self.handle_message)
        
        # Создаем главное окно
        self.root = tk.Tk()
        
        # Устанавливаем заголовок с портом
        if server_port != 8765:
            self.root.title(f"Мессенджер - {username} (сервер: {server_ip}:{server_port})")
        else:
            self.root.title(f"Мессенджер - {username} (сервер: {server_ip})")
        
        self.root.geometry("1100x750")
        
        self.main_window = MainWindow(
            self.root,
            self.ui_settings,
            self.username,
            self.server_ip,
            f":{self.server_port}" if self.server_port != 8765 else "",
            on_user_select=self.on_user_select,
            on_send_message=self.send_message,
            on_start_call=self.start_call,
            on_record_voice=self.record_voice,
            on_send_file=self.send_file_dialog,
            on_open_ui_settings=self.open_ui_settings,
            on_open_audio_settings=self.open_audio_settings,
            on_reconnect=self.reconnect,
            on_refresh_users=self.refresh_users,
            on_show_help=self.show_help,
            on_show_about=self.show_about,
            on_emoji_picker=self.show_emoji_picker,
            on_increase_font=self.increase_font,
            on_decrease_font=self.decrease_font,
            on_set_theme=self.set_theme,
            on_clear_chat=self.clear_chat,
            on_sync_group_rooms=self.sync_group_rooms
        )
        
        # Устанавливаем обработчики для групповых звонков
        self.main_window.on_create_group_room = self.create_group_room_new
        self.main_window.on_join_group_room = self.join_group_room_new
        
        # Запускаем периодическую очистку
        self.start_time = time.time()
        self.root.after(60000, self.cleanup_old_transfers)  # Каждую минуту
        
        # Запускаем подключение с аутентификацией
        self.network.start(username, self.on_connect_result, 
                          password=password, device_id=device_id, 
                          session_token=session_token)
        
        # Запускаем главный цикл
        self.root.mainloop()
    
    def _create_dirs(self):
        """Создание необходимых папок"""
        dirs = ['downloads/images', 'downloads/videos', 'downloads/files', 'downloads/voice']
        for d in dirs:
            os.makedirs(d, exist_ok=True)
    
    def _load_user_settings(self):
        """Загрузить настройки пользователя"""
        # Загружаем настройки аудио
        self.settings_manager.load_audio_settings(self.audio_manager)
        
        # Загружаем настройки чата
        self.settings_manager.load_chat_settings(self.ui_settings)
        
        print(f"👤 Настройки загружены для пользователя {self.username}")
    
    def _load_all_chat_histories(self):
        """Загрузить историю всех чатов"""
        history_dir = 'client_data/history'
        if not os.path.exists(history_dir):
            os.makedirs(history_dir, exist_ok=True)
            return
        
        # Ищем все файлы с историей, где участвует этот пользователь
        for filename in os.listdir(history_dir):
            if not filename.endswith('.json'):
                continue
            
            # Формат файла: пользователь1_пользователь2.json
            parts = filename.replace('.json', '').split('_')
            if len(parts) != 2:
                continue
            
            user1, user2 = parts
            
            # Если текущий пользователь участвует в этом чате
            if self.username in [user1, user2]:
                # Определяем собеседника
                other_user = user2 if user1 == self.username else user1
                
                filepath = os.path.join(history_dir, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        messages = json.load(f)
                        self.messages[other_user] = messages
                        print(f"📚 Загружена история с {other_user}: {len(messages)} сообщений")
                except Exception as e:
                    print(f"Ошибка загрузки истории {filename}: {e}")
    
    def save_chat_history(self, chat_with):
        """Сохранить историю чата"""
        # Проверяем наличие сообщений
        if chat_with not in self.all_messages:
            print(f"⚠️ all_messages[{chat_with}] не существует, создаём")
            self.all_messages[chat_with] = []
        
        messages = self.all_messages[chat_with]
        
        if not messages:
            print(f"⚠️ Нет сообщений для сохранения с {chat_with}")
            return
        
        history_dir = 'client_data/history'
        os.makedirs(history_dir, exist_ok=True)
        
        users = sorted([self.username, chat_with])
        filename = f"{users[0]}_{users[1]}.json"
        filepath = os.path.join(history_dir, filename)
        
        print(f"💾 Сохраняем {len(messages)} сообщений в {filepath}")
        
        # Для отладки: выводим типы сохраняемых сообщений
        types = {}
        for msg in messages:
            t = msg.get('type', 'text')
            types[t] = types.get(t, 0) + 1
        print(f"   Типы: {types}")
        
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(messages, f, ensure_ascii=False, indent=2)
            
            file_size = os.path.getsize(filepath)
            print(f"✅ Сохранено, размер файла: {file_size} байт")
            
        except Exception as e:
            print(f"❌ Ошибка сохранения: {e}")
            import traceback
            traceback.print_exc()

    def update_connection_status(self, text, color):
        """Обновление статуса подключения"""
        self.status_label.config(text=f"Статус: {text}", foreground=color)
        
        # Если статус "Ошибка", показываем кнопку переподключения
        if text == "Ошибка":
            self.reconnect_btn.config(text="🔄 Переподключиться", 
                                       style='Accent.TButton')
        else:
            self.reconnect_btn.config(text="Переподкл.", style='TButton')

    def on_connection_lost(self):
        """Обработка потери соединения"""
        print("🔌 Соединение потеряно")
        self.connected = False
        self.root.after(0, lambda: self.main_window.update_connection_status(
            "Переподключение...", "orange"))

        
        # Блокируем отправку сообщений
        self.root.after(0, lambda: self.main_window.disable_chat())
    
    def on_connection_restored(self):
        """Обработка восстановления соединения"""
        print("✅ Соединение восстановлено")
        self.connected = True
        self.root.after(0, lambda: self.main_window.update_connection_status(
            "Подключено", "green"))
        self.root.after(0, lambda: self.main_window.enable_chat())

    def on_connect_result(self, success, users, error_message=None):
        """Обработка результата подключения"""
        if success:
            self.connected = True
            self.users = users
            self.root.after(0, self.main_window.update_connection_status, "Подключено", "green")
            self.root.after(0, self.main_window.enable_chat)
            self.root.after(0, self.main_window.update_users_list, users)
            print(f"✅ Успешное подключение к серверу")
            
            # Уведомление
            self.show_notification(
                "✅ Подключено",
                f"Вы успешно подключились к серверу",
                "success",
                2000
            )
        else:
            self.connected = False
            self.root.after(0, self.main_window.update_connection_status, "Ошибка", "red")
            
            if error_message:
                error_text = error_message
            else:
                error_text = "Не удалось подключиться к серверу"
            
            print(f"❌ Ошибка подключения: {error_text}")
            
            # Не показываем messagebox при каждой ошибке переподключения
            # Только если это не автоматическое переподключение
            if "переподключение" not in error_text.lower():
                self.root.after(0, lambda: self.show_connection_error(error_text))
    
    def show_connection_error(self, error_message):
        """Показать ошибку подключения"""
        self.show_notification(
            "❌ Ошибка",
            error_message,
            "error",
            5000
        )
        messagebox.showerror("Ошибка подключения", error_message)
    
    def on_user_select(self, user):
        """Выбор пользователя для чата"""
        print(f"\n👤 ВЫБРАН ПОЛЬЗОВАТЕЛЬ: {user}")
        
        self.current_chat = user
        self.main_window.set_chat_title(f"Чат с {user}")
        
        # Загружаем историю
        if user not in self.all_messages or not self.all_messages[user]:
            print(f"📚 Загрузка истории для {user}...")
            self.all_messages[user] = self.load_chat_history(user) or []
        else:
            print(f"📚 История уже загружена: {len(self.all_messages[user])} сообщений")
        
        # Синхронизируем messages с all_messages
        self.messages[user] = self.all_messages[user].copy()
        
        print(f"📋 Отображаем {len(self.messages[user])} сообщений")
        
        # Отображаем
        self.main_window.display_all_messages(user, self.messages[user], self)
        
        # Устанавливаем статусы для СТАРЫХ сообщений
        self.root.after(500, lambda: self._fix_old_message_statuses(user))
        
        # Прокрутка вниз
        if hasattr(self.main_window, 'scroll_to_bottom'):
            self.root.after(200, self.main_window.scroll_to_bottom)
    
    def _fix_old_message_statuses(self, user):
        """Исправить статусы старых сообщений"""
        print(f"\n🔧 ИСПРАВЛЕНИЕ СТАТУСОВ для {user}")
        
        if user not in self.all_messages:
            print(f"   ❌ Нет сообщений для {user}")
            return
        
        messages = self.all_messages[user]
        print(f"   Всего сообщений: {len(messages)}")
        
        fixed = 0
        skipped = 0
        
        for i, msg in enumerate(messages):
            if msg['from'] == self.username:
                message_id = msg.get('message_id')
                if message_id:
                    # Проверяем, есть ли виджет
                    if message_id in self.message_bubbles:
                        # Устанавливаем статус DELIVERED для всех старых сообщений
                        self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
                        fixed += 1
                        print(f"   ✅ [{i}] Статус для {message_id[:10]}... исправлен")
                    else:
                        skipped += 1
                        print(f"   ⚠️ [{i}] Виджет для {message_id[:10]}... не найден")
        
        print(f"   📊 Итого: исправлено {fixed}, пропущено {skipped}")
        
        # Если есть пропущенные, пробуем ещё раз через секунду
        if skipped > 0:
            print(f"   🔄 Повторная попытка через 1 секунду...")
            self.root.after(1000, lambda: self._fix_old_message_statuses(user))

    def _set_final_statuses(self, user):
        """Установка статусов для всех своих сообщений"""
        print(f"\n📊 УСТАНОВКА ФИНАЛЬНЫХ СТАТУСОВ для чата с {user}")
        
        if user not in self.all_messages:
            print(f"❌ Нет сообщений для {user}")
            return
        
        # Счетчики для отладки
        total_own = 0
        updated = 0
        not_found = 0
        
        for msg in self.all_messages[user]:
            if msg['from'] == self.username:
                total_own += 1
                message_id = msg.get('message_id')
                
                if message_id and message_id in self.message_bubbles:
                    # Обновляем статус через статус-менеджер
                    self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
                    updated += 1
                    print(f"   ✅ Статус для {message_id} обновлён")
                else:
                    not_found += 1
                    print(f"   ⚠️ Виджет для {message_id} не найден")
        
        print(f"📊 ИТОГО: своих сообщений: {total_own}, обновлено: {updated}, не найдено: {not_found}")
        
        # Если не все виджеты найдены, пробуем ещё раз
        if not_found > 0:
            print(f"🔄 Повторная попытка через 1 секунду...")
            self.root.after(1000, lambda: self._retry_missing_statuses(user, updated))
    
    def _retry_missing_statuses(self, user, previous_updated):
        """Повторная попытка для пропущенных статусов"""
        print(f"\n🔄 ПОВТОРНАЯ УСТАНОВКА СТАТУСОВ для чата с {user}")
        
        if user not in self.all_messages:
            return
        
        updated = 0
        for msg in self.all_messages[user]:
            if msg['from'] == self.username:
                message_id = msg.get('message_id')
                
                if message_id and message_id in self.message_bubbles:
                    # Проверяем, не обновляли ли уже
                    current_status = self.status_manager.get_message_status(message_id)
                    if current_status and current_status.get('status') != MessageStatus.DELIVERED:
                        self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
                        updated += 1
                        print(f"   ✅ Статус для {message_id} обновлён (повторно)")
        
        print(f"📊 Повторно обновлено: {updated}")

    def get_message_status(self, message_id):
        """Получить статус сообщения"""
        if message_id in self.messages:
            return self.messages[message_id].get_status_info()
        return None
    
#    def _set_initial_message_statuses(self, user):
#        """Установить начальные статусы для сообщений"""
#        print(f"📊 Установка начальных статусов для чата с {user}")
#        
#        if user not in self.all_messages:
#            return
#        
#        # Даем больше времени на создание виджетов
#        self.root.after(1000, lambda: self._force_set_statuses(user))
    
    def _force_set_statuses(self, user):
        """Принудительная установка статусов"""
        print(f"📊 Принудительная установка статусов для чата с {user}")
        
        for msg in self.all_messages[user]:
            if msg['from'] == self.username:
                message_id = msg.get('message_id')
                if message_id:
                    # Проверяем, есть ли уже виджет
                    if message_id in self.message_bubbles:
                        self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
                        print(f"   ✅ Статус для {message_id} установлен")

    def load_chat_history(self, chat_with):
        """Загрузить историю чата из файла"""
        history_dir = 'client_data/history'
        os.makedirs(history_dir, exist_ok=True)
        
        users = sorted([self.username, chat_with])
        filename = f"{users[0]}_{users[1]}.json"
        filepath = os.path.join(history_dir, filename)
        
        if not os.path.exists(filepath):
            print(f"ℹ️ Файл истории для {chat_with} не найден")
            return []
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                messages = json.load(f)
            
            print(f"📚 Загружено {len(messages)} сообщений из истории с {chat_with}")
            
            # Анализ загруженных сообщений
            types = {}
            for msg in messages:
                t = msg.get('type', 'text')
                types[t] = types.get(t, 0) + 1
                
                # Проверяем наличие данных
                if t == 'video' and 'video_data' not in msg:
                    print(f"   ⚠️ Видео сообщение {msg.get('message_id', 'NO_ID')} без данных!")
                elif t == 'audio_file' and 'audio_data' not in msg:
                    print(f"   ⚠️ Аудиофайл {msg.get('message_id', 'NO_ID')} без данных!")
            
            print(f"   Загружено типов: {types}")
            
            return messages
        except Exception as e:
            print(f"❌ Ошибка загрузки: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def send_message(self, message):
        """Отправка текстового сообщения"""
        if not self.connected or not self.current_chat:
            return
        
        message_id = f"msg_{int(time.time())}_{self.username}"
        
        self.network.send({
            'type': 'private_message',
            'to': self.current_chat,
            'message': message,
            'message_id': message_id
        })
        
        self._add_local_message(message_id, {
            'from': self.username,
            'type': 'text',
            'message': message,
            'timestamp': datetime.now().isoformat(),
            'message_id': message_id,
            'reactions': {}
        })
    
    def _add_local_message(self, message_id, msg_data):
        """Добавление сообщения локально"""
        # Инициализируем структуры данных
        if self.current_chat not in self.messages:
            self.messages[self.current_chat] = []
        
        if self.current_chat not in self.all_messages:
            self.all_messages[self.current_chat] = []
        
        # Добавляем сообщение
        self.messages[self.current_chat].append(msg_data)
        self.all_messages[self.current_chat].append(msg_data)
        
        msg_type = msg_data.get('type', 'text')
        print(f"📝 _add_local_message: {msg_type} {message_id[:10]}...")
        print(f"   all_messages[{self.current_chat}] теперь содержит {len(self.all_messages[self.current_chat])} сообщений")
        
        # Отображаем в интерфейсе
        self.main_window.display_message(self.current_chat, msg_data, self)
        
        # Сохраняем историю СРАЗУ
        self.save_chat_history(self.current_chat)
        
        # Регистрируем статус (если нужно)
        if msg_data['from'] == self.username and msg_type == 'text':
            self.status_manager.update_status(message_id, MessageStatus.SENDING)
            self.status_manager.wait_for_confirmation(
                message_id,
                lambda status: self.root.after(0, lambda: self.update_message_status(message_id, status))
            )
    
    def update_message_status(self, message_id, status):
        """Обновление статуса сообщения"""
        if hasattr(self, 'status_manager'):
            self.status_manager.update_status(message_id, status)
            print(f"🔄 Статус сообщения {message_id} обновлен на {status}")
    
    def send_with_confirmation(self, message_data, message_id, timeout=60, msg_data=None):
        """Отправить сообщение с подтверждением доставки"""
        print(f"📤 Отправка сообщения {message_id} с подтверждением")
        
        # Если переданы данные сообщения, добавляем локально и устанавливаем статус
        if msg_data:
            self._add_local_message(message_id, msg_data)
        else:
            # Регистрируем ожидание подтверждения
            self.status_manager.wait_for_confirmation(
                message_id,
                lambda status: self.root.after(0, lambda: self.update_message_status(message_id, status)),
                timeout=timeout
            )
            # Устанавливаем статус "отправляется"
            self.update_message_status(message_id, MessageStatus.SENDING)
        
        # Отправляем сообщение
        self.network.send(message_data)
    
    def show_audio_quality_dialog(self, file_path, file_size):
        """Диалог выбора качества аудио"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Настройка аудио")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(main_frame, text="Настройка качества аудио", 
                 font=('Arial', 14, 'bold')).pack(pady=10)
        
        filename = os.path.basename(file_path)
        ttk.Label(main_frame, text=f"Файл: {filename}").pack()
        ttk.Label(main_frame, text=f"Размер: {file_size/1024/1024:.1f} МБ").pack()
        
        ttk.Label(main_frame, text="\nВыберите качество:").pack(pady=10)
        
        quality_var = tk.StringVar(value="high")
        
        qualities = [
            ("💿 Высокое (44100 Hz, стерео)", "high", "~10 МБ/мин"),
            ("🎵 Среднее (22050 Hz, моно)", "medium", "~2.5 МБ/мин"),
            ("📱 Низкое (11025 Hz, моно)", "low", "~0.6 МБ/мин")
        ]
        
        for text, value, note in qualities:
            frame = ttk.Frame(main_frame)
            frame.pack(fill=tk.X, pady=2)
            
            rb = ttk.Radiobutton(frame, text=text, variable=quality_var, value=value)
            rb.pack(side=tk.LEFT)
            
            ttk.Label(frame, text=note, foreground='gray').pack(side=tk.LEFT, padx=10)
        
        # Кнопки
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=20)
        
        def convert_and_send():
            quality = quality_var.get()
            dialog.destroy()
            threading.Thread(target=self.process_and_send_audio,
                           args=(file_path, quality),
                           daemon=True).start()
        
        ttk.Button(btn_frame, text="Конвертировать и отправить", 
                  command=convert_and_send).pack(pady=5)
        ttk.Button(btn_frame, text="Отмена", 
                  command=dialog.destroy).pack()
    
    def process_and_send_audio(self, input_path, quality):
        """Обработка и отправка аудио"""
        try:
            from pydub import AudioSegment
            import tempfile
            import wave
            
            print(f"🔄 Обработка аудио: {input_path} (качество: {quality})")
            
            # Загружаем аудио
            audio = AudioSegment.from_file(input_path)
            
            # Настройка параметров в зависимости от качества
            if quality == "high":
                frame_rate = 44100
                channels = 2
                sample_width = 2  # 16-bit
            elif quality == "medium":
                frame_rate = 22050
                channels = 1
                sample_width = 2
            else:  # low
                frame_rate = 11025
                channels = 1
                sample_width = 2
            
            # Конвертируем
            audio = audio.set_frame_rate(frame_rate)
            audio = audio.set_channels(channels)
            audio = audio.set_sample_width(sample_width)
            
            # Создаем временный WAV файл
            with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp:
                temp_path = tmp.name
            
            # Экспортируем в WAV с правильными параметрами
            audio.export(temp_path, format="wav", parameters=["-acodec", "pcm_s16le"])
            
            # Проверяем, что файл действительно WAV
            try:
                with wave.open(temp_path, 'rb') as wav_file:
                    print(f"✅ WAV файл создан успешно:")
                    print(f"   Каналы: {wav_file.getnchannels()}")
                    print(f"   Ширина сэмпла: {wav_file.getsampwidth()}")
                    print(f"   Частота: {wav_file.getframerate()}")
                    print(f"   Фреймов: {wav_file.getnframes()}")
            except Exception as e:
                print(f"❌ Созданный файл не является корректным WAV: {e}")
                # Пробуем другой метод экспорта
                audio.export(temp_path, format="wav", codec="pcm_s16le")
            
            # Получаем размер и длительность
            file_size = os.path.getsize(temp_path)
            duration = len(audio) / 1000.0  # в секундах
            
            # Генерируем имя для отправки
            original_name = os.path.basename(input_path)
            base_name = os.path.splitext(original_name)[0]
            filename = f"{base_name}_converted.wav"
            
            # Создаем message_id
            message_id = f"audio_{int(time.time())}_{self.username}"
            
            # Читаем сконвертированный файл
            with open(temp_path, 'rb') as f:
                file_data = f.read()
            
            # Кодируем в base64
            file_base64 = base64.b64encode(file_data).decode('utf-8')
            
            # Удаляем временный файл
            try:
                os.unlink(temp_path)
            except:
                pass
            
            print(f"📤 Отправка аудио: {filename}")
            print(f"   Размер файла: {file_size} bytes")
            print(f"   Размер base64: {len(file_base64)} символов")
            print(f"   Длительность: {duration:.1f} сек")
            
            # Создаем данные сообщения
            msg_data = {
                'from': self.username,
                'type': 'audio_file',
                'filename': filename,
                'file_size': file_size,
                'audio_data': file_base64,
                'duration': duration,
                'timestamp': datetime.now().isoformat(),
                'message_id': message_id,
                'reactions': {},
                'quality': quality
            }
            
            # Отправляем
            self.send_with_confirmation({
                'type': 'audio_file_message',
                'to': self.current_chat,
                'filename': filename,
                'file_size': file_size,
                'audio_data': file_base64,
                'duration': duration,
                'timestamp': datetime.now().isoformat(),
                'message_id': message_id
            }, message_id, timeout=120, msg_data=msg_data)
            
            self.root.after(0, lambda: self.add_system_message(
                f"✅ Аудио отправлено (качество: {quality})"))
            
        except ImportError as e:
            print(f"❌ Ошибка импорта: {e}")
            self.root.after(0, lambda: messagebox.showerror(
                "Ошибка", "pydub не установлен.\nУстановите: pip install pydub"))
        except Exception as e:
            print(f"❌ Ошибка обработки аудио: {e}")
            import traceback
            traceback.print_exc()
            self.root.after(0, lambda: messagebox.showerror(
                "Ошибка", f"Не удалось обработать аудио:\n{str(e)}"))
    
    async def handle_message(self, data):
        """Обработка входящих сообщений"""
        msg_type = data.get('type')
        print(f"📨 ПОЛУЧЕНО: {msg_type}")
        
        # ===== ПОДТВЕРЖДЕНИЯ =====
        if msg_type == 'message_sent':
            message_id = data['message_id']
            self.root.after(0, lambda: self.update_message_status(message_id, MessageStatus.SENT))
            print(f"✅ Сообщение {message_id} отправлено")
        
        elif msg_type == 'message_error':
            message_id = data['message_id']
            error = data.get('error', 'Неизвестная ошибка')
            self.root.after(0, lambda: self.update_message_status(message_id, MessageStatus.FAILED))
            print(f"❌ Ошибка отправки {message_id}: {error}")
        
        elif msg_type == 'message_delivered':
            message_id = data['message_id']
            self.root.after(0, lambda: self.update_message_status(message_id, MessageStatus.DELIVERED))
            print(f"📨 Сообщение {message_id} доставлено")
        
        elif msg_type == 'message_read':
            message_id = data['message_id']
            self.root.after(0, lambda: self.update_message_status(message_id, MessageStatus.READ))
            print(f"👁 Сообщение {message_id} прочитано")
        
        # ===== ПОЛЬЗОВАТЕЛИ =====
        elif msg_type == 'user_joined':
            username = data['username']
            if username not in self.users and username != self.username:
                self.users.append(username)
                self.root.after(0, self.main_window.update_users_list, self.users)
                self.root.after(0, lambda: self.add_system_message(f"{username} присоединился"))
                # Уведомление
                self.show_notification(
                    "👤 Пользователь онлайн",
                    f"{username} присоединился к чату",
                    "success",
                    3000
                )
        
        elif msg_type == 'user_left':
            username = data['username']
            if username in self.users:
                self.users.remove(username)
                self.root.after(0, self.main_window.update_users_list, self.users)
                self.root.after(0, lambda: self.add_system_message(f"{username} покинул чат"))
        
        # ===== СООБЩЕНИЯ =====
        elif msg_type == 'private_message':
            from_user = data['from']
            message = data['message']
            timestamp = data.get('timestamp')
            message_id = data.get('message_id', f"msg_{int(time.time())}_{from_user}")
            
            # Инициализация
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'text',
                'message': message,
                'timestamp': timestamp,
                'message_id': message_id,
                'reactions': {}
            }
            
            # Добавляем в оба хранилища
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            
            print(f"📥 Сообщение от {from_user}. Всего в all_messages: {len(self.all_messages[from_user])}")
            
            # Отображение и уведомление
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            else:
                self.root.after(0, lambda: self.add_system_message(f"Новое сообщение от {from_user}", True))
            
            # Подтверждение и сохранение
            self.network.send({
                'type': 'message_delivered',
                'to': from_user,
                'message_id': message_id
            })
            
            self.save_chat_history(from_user)
        
        # ===== РЕАКЦИИ =====
        elif msg_type == 'message_reaction':
            from_user = data['from']
            message_id = data['message_id']
            reaction = data['reaction']
            username = data['username']
            is_remove = data.get('remove', False)
            
            print(f"📨 ПОЛУЧЕНО: message_reaction {reaction} от {username} (remove={is_remove})")
            print(f"   для сообщения {message_id} от пользователя {from_user}")
            
            # Ищем сообщение во всех чатах
            found = False
            for chat_user, messages in self.messages.items():
                for msg in messages:
                    if msg.get('message_id') == message_id:
                        if 'reactions' not in msg:
                            msg['reactions'] = {}
                        
                        if is_remove:
                            if reaction in msg['reactions'] and username in msg['reactions'][reaction]:
                                msg['reactions'][reaction].remove(username)
                                if not msg['reactions'][reaction]:
                                    del msg['reactions'][reaction]
                                print(f"✅ Реакция {reaction} удалена из истории")
                        else:
                            if reaction not in msg['reactions']:
                                msg['reactions'][reaction] = []
                            if username not in msg['reactions'][reaction]:
                                msg['reactions'][reaction].append(username)
                                print(f"✅ Реакция {reaction} добавлена в историю")
                        
                        # Обновляем отображение, если это текущий чат
                        if message_id in self.message_bubbles:
                            print(f"🔄 Обновляем отображение пузырька {message_id}")
                            self.message_bubbles[message_id].update_reactions(msg.get('reactions', {}))
                        else:
                            print(f"⚠️ Пузырек для сообщения {message_id} не найден")
                        
                        found = True
                        break
                if found:
                    break
            
            if not found:
                print(f"⚠️ Сообщение {message_id} не найдено в истории")
            
            # Сохраняем историю
            if self.current_chat:
                self.save_chat_history(self.current_chat)
        
        # ===== ОБЫЧНЫЕ ЗВОНКИ =====
        elif msg_type == 'incoming_call':
            from_user = data['from']
            call_id = data['call_id']
            print(f"📞 ПОЛУЧЕНО: incoming_call от {from_user}")
            self.root.after(0, lambda: self.answer_call(from_user, call_id))
        
        elif msg_type == 'call_accepted':
            from_user = data['from']
            call_id = data['call_id']
            print(f"✅ ПОЛУЧЕНО: call_accepted от {from_user}")
            if self.active_call and self.active_call['id'] == call_id:
                self.root.after(0, lambda: self.call_accepted(call_id))
        
        elif msg_type == 'call_rejected':
            from_user = data['from']
            call_id = data['call_id']
            print(f"❌ ПОЛУЧЕНО: call_rejected от {from_user}")
            if self.active_call and self.active_call['id'] == call_id:
                self.root.after(0, lambda: self.call_rejected(call_id))
        
        elif msg_type == 'call_connected':
            to_user = data.get('to')
            call_id = data['call_id']
            print(f"🔊 ПОЛУЧЕНО: call_connected для {call_id}")
            if self.call_window and self.call_window.call_id == call_id:
                self.root.after(0, lambda: self.call_window.call_connected())
        
        elif msg_type == 'call_ended':
            from_user = data['from']
            call_id = data['call_id']
            print(f"📴 ПОЛУЧЕНО: call_ended от {from_user}")
            self.root.after(0, lambda: self.call_ended(call_id, True))
        
        elif msg_type == 'call_end_confirmed':
            call_id = data['call_id']
            print(f"✅ ПОЛУЧЕНО: подтверждение завершения звонка {call_id}")
            if self.active_call and self.active_call['id'] == call_id:
                self.call_ended(call_id, True)
        
        elif msg_type == 'call_audio':
            from_user = data['from']
            call_id = data['call_id']
            audio = data['audio']
            if self.call_window and self.call_window.call_id == call_id:
                self.call_window.receive_audio(audio)
        
        # ===== ГОЛОСОВЫЕ СООБЩЕНИЯ =====
        elif msg_type == 'voice_message':
            from_user = data['from']
            audio = data['audio']
            duration = data.get('duration', 0)
            sample_rate = data.get('sample_rate', 44100)
            message_id = data.get('message_id', f"voice_{int(time.time())}_{from_user}")
            timestamp = data.get('timestamp')
            
            print(f"🎤 ПОЛУЧЕНО голосовое от {from_user}, ID: {message_id}")
            
            # Инициализация
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'voice',
                'duration': duration,
                'sample_rate': sample_rate,
                'audio': audio,
                'timestamp': timestamp,
                'message_id': message_id,
                'reactions': {}
            }
            
            # ВАЖНО: добавляем в ОБА хранилища
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            
            print(f"   ✅ Голосовое добавлено в all_messages[{from_user}], всего: {len(self.all_messages[from_user])}")
            
            # Отображение
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            else:
                self.root.after(0, lambda: self.add_system_message(f"Голосовое от {from_user}", True))
            
            # Отправляем подтверждение
            self.network.send({
                'type': 'message_delivered',
                'to': from_user,
                'message_id': message_id
            })
            
            # Сохраняем историю
            self.save_chat_history(from_user)

        # ===== АУДИОФАЙЛЫ (НЕ ЧАНКОВАННЫЕ) =====
        elif msg_type == 'audio_file_message':
            from_user = data['from']
            filename = data.get('filename')
            file_size = data.get('file_size', 0)
            audio_data = data.get('audio_data') or data.get('audio')  # Проверяем оба варианта
            timestamp = data.get('timestamp')
            message_id = data.get('message_id', f"audio_{int(time.time())}_{from_user}")
            
            print(f"🎵 ПОЛУЧЕН аудиофайл от {from_user}: {filename}")
            print(f"   Размер: {file_size} bytes, ID: {message_id}")
            print(f"   audio_data присутствует: {audio_data is not None}")
            if audio_data:
                print(f"   Размер base64: {len(audio_data)} символов")
            
            # Инициализация
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'audio_file',
                'filename': filename,
                'file_size': file_size,
                'audio_data': audio_data,
                'timestamp': timestamp,
                'message_id': message_id,
                'reactions': {}
            }
            
            # Добавляем в ОБА хранилища
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            
            print(f"   ✅ Аудиофайл добавлен в all_messages[{from_user}], всего: {len(self.all_messages[from_user])}")
            
            # Отображение
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            else:
                self.root.after(0, lambda: self.add_system_message(f"Аудиофайл от {from_user}", True))
            
            # Отправляем подтверждение
            self.network.send({
                'type': 'message_delivered',
                'to': from_user,
                'message_id': message_id
            })
            
            # Сохраняем историю
            self.save_chat_history(from_user)
        
        # ===== АУДИОФАЙЛЫ (ЧАНКОВАННЫЕ) =====
        elif msg_type == 'audio_file_info':
            from_user = data['from']
            filename = data['filename']
            file_size = data['file_size']
            total_chunks = data['total_chunks']
            file_id = data['file_id']
            timestamp = data.get('timestamp')
            
            print(f"📦 Получение аудиофайла чанками: {filename} ({total_chunks} чанков)")
            
            # Проверяем, не получаем ли мы уже этот файл
            if file_id not in self.file_transfers:
                self.file_transfers[file_id] = {
                    'filename': filename,
                    'total_chunks': total_chunks,
                    'received_chunks': [None] * total_chunks,
                    'file_size': file_size,
                    'from': from_user,
                    'file_type': 'audio',
                    'timestamp': timestamp,
                    'message_added': False  # Флаг, что сообщение еще не добавлено
                }
                
                # Добавляем временное сообщение о получении
                self.root.after(0, lambda: self.add_system_message(f"Получение аудио: {filename}"))
            else:
                print(f"⚠️ Файл {file_id} уже в процессе получения")
        
        elif msg_type == 'audio_file_chunk':
            from_user = data['from']
            file_id = data['file_id']
            chunk_index = data['chunk_index']
            chunk_data = data['data']
            is_last = data.get('is_last', False)
            
            if file_id in self.file_transfers:
                transfer = self.file_transfers[file_id]
                
                # Проверяем, не был ли уже этот чанк получен
                if chunk_index < len(transfer['received_chunks']) and transfer['received_chunks'][chunk_index] is None:
                    transfer['received_chunks'][chunk_index] = chunk_data
                    
                    received = sum(1 for c in transfer['received_chunks'] if c is not None)
                    total = transfer['total_chunks']
                    
                    # Обновляем прогресс
                    self.root.after(0, lambda: self.main_window.update_progress(
                        f"Получение аудио: {received}/{total}", total, received))
                    
                    print(f"   Получен чанк {chunk_index + 1}/{total} для {filename}")
                    
                    if received == total:
                        # Все чанки получены, собираем файл
                        print(f"✅ Все чанки получены для {filename}, начинаем сборку")
                        asyncio.create_task(self.assemble_audio_file(file_id))
                else:
                    print(f"⚠️ Чанк {chunk_index} для файла {file_id} уже был получен или индекс вне диапазона")
            else:
                print(f"⚠️ Получен чанк для неизвестного файла {file_id}")
        
        elif msg_type == 'audio_file_chunk':
            from_user = data['from']
            file_id = data['file_id']
            chunk_index = data['chunk_index']
            chunk_data = data['data']
            is_last = data.get('is_last', False)
            
            if file_id in self.file_transfers:
                transfer = self.file_transfers[file_id]
                
                # Проверяем, не был ли уже этот чанк получен
                if transfer['received_chunks'][chunk_index] is None:
                    transfer['received_chunks'][chunk_index] = chunk_data
                    
                    received = sum(1 for c in transfer['received_chunks'] if c is not None)
                    total = transfer['total_chunks']
                    
                    self.root.after(0, lambda: self.main_window.update_progress(
                        f"Получение аудио: {received}/{total}", total, received))
                    
                    if received == total:
                        # Все чанки получены, собираем файл
                        asyncio.create_task(self.assemble_audio_file(file_id))
                else:
                    print(f"⚠️ Чанк {chunk_index} для файла {file_id} уже был получен")
            
            self.save_chat_history(from_user)
            print(f"✅ Аудиофайл {filename} от {from_user} сохранён в истории")

        # ===== ИЗОБРАЖЕНИЯ =====
        elif msg_type == 'image_message':
            from_user = data['from']
            image_data = data['image']
            filename = data['filename']
            file_size = data.get('file_size', 0)
            timestamp = data.get('timestamp')
            message_id = data.get('message_id', f"img_{int(time.time())}_{from_user}")
            
            # Инициализация
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'image',
                'image_data': image_data,
                'filename': filename,
                'file_size': file_size,
                'timestamp': timestamp,
                'message_id': message_id,
                'reactions': {}
            }
            
            # Добавляем
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            
            print(f"🖼️ Изображение от {from_user}. Всего: {len(self.all_messages[from_user])}")
            
            # Отображение
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            else:
                self.root.after(0, lambda: self.add_system_message(f"Изображение от {from_user}", True))
            
            self.network.send({
                'type': 'message_delivered',
                'to': from_user,
                'message_id': message_id
            })
            
            self.save_chat_history(from_user)
        
        # ===== ВИДЕО =====
        elif msg_type == 'video_message':
            from_user = data['from']
            video_data = data.get('video')
            filename = data.get('filename')
            file_size = data.get('file_size', 0)
            timestamp = data.get('timestamp')
            message_id = data.get('message_id', f"vid_{int(time.time())}_{from_user}")
            
            print(f"🎥 ПОЛУЧЕНО видео от {from_user}: {filename} ({file_size} bytes)")
            
            # Инициализация
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            # Создаём данные сообщения
            msg_data = {
                'from': from_user,
                'type': 'video',
                'video_data': video_data,
                'filename': filename,
                'file_size': file_size,
                'timestamp': timestamp,
                'message_id': message_id,
                'reactions': {}
            }
            
            # Добавляем в ОБА хранилища
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            
            print(f"   ✅ Видео добавлено в all_messages[{from_user}], всего: {len(self.all_messages[from_user])}")
            
            # Отображение
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            else:
                self.root.after(0, lambda: self.add_system_message(f"Видео от {from_user}", True))
            
            # Отправляем подтверждение
            self.network.send({
                'type': 'message_delivered',
                'to': from_user,
                'message_id': message_id
            })
            
            # Сохраняем историю
            self.save_chat_history(from_user)
        
        # ===== ФАЙЛЫ =====
        elif msg_type == 'file_info':
            from_user = data['from']
            filename = data['filename']
            file_size = data['file_size']
            total_chunks = data['total_chunks']
            file_id = data['file_id']
            file_type = data.get('file_type', 'unknown')
            message_id = data.get('message_id')
            
            print(f"\n📁 ПОЛУЧЕНА ИНФОРМАЦИЯ О ФАЙЛЕ:")
            print(f"   Файл: {filename}")
            print(f"   Размер: {file_size}")
            print(f"   Чанков: {total_chunks}")
            print(f"   ID: {file_id}")
            print(f"   От: {from_user}")
            
            if file_id not in self.file_transfers:
                self.file_transfers[file_id] = {
                    'filename': filename,
                    'total_chunks': total_chunks,
                    'received_chunks': [None] * total_chunks,
                    'file_size': file_size,
                    'from': from_user,
                    'file_type': file_type,
                    'message_id': message_id
                }
                print(f"   ✅ Создана запись о передаче")
            else:
                print(f"   ⚠️ Файл {file_id} уже в процессе получения")
            
            self.root.after(0, lambda: self.add_system_message(f"Получение: {filename}"))
        
        elif msg_type == 'file_chunk':
            from_user = data['from']
            file_id = data['file_id']
            chunk_index = data['chunk_index']
            chunk_data = data['data']
            is_last = data.get('is_last', False)
            
            if file_id in self.file_transfers:
                transfer = self.file_transfers[file_id]
                
                # Проверяем индекс
                if chunk_index < len(transfer['received_chunks']):
                    if transfer['received_chunks'][chunk_index] is None:
                        transfer['received_chunks'][chunk_index] = chunk_data
                        
                        received = sum(1 for c in transfer['received_chunks'] if c is not None)
                        total = transfer['total_chunks']
                        
                        print(f"   Получен чанк {chunk_index+1}/{total} для {transfer['filename']}")
                        
                        # Обновляем прогресс
                        self.root.after(0, lambda: self.main_window.update_progress(
                            f"Получение: {received}/{total}", total, received))
                        
                        # Если все чанки получены, собираем файл
                        if received == total:
                            print(f"✅ Все чанки получены для {transfer['filename']}, запускаем сборку")
                            asyncio.create_task(self.assemble_file(file_id))
                    else:
                        print(f"   ⚠️ Чанк {chunk_index} уже был получен")
                else:
                    print(f"   ❌ Неверный индекс чанка: {chunk_index}")
            else:
                print(f"   ❌ Файл {file_id} не найден в transfers")
        
        # ===== ОЧИСТКА ЧАТА =====
        elif msg_type == 'clear_chat':
            from_user = data['from']
            clear_id = data['clear_id']
            
            print(f"🗑️ ПОЛУЧЕНО: clear_chat от {from_user}")
            
            # Очищаем чат с этим пользователем
            if from_user in self.messages:
                self.messages[from_user] = []
            
            if from_user in self.all_messages:
                self.all_messages[from_user] = []
            
            # Если это текущий чат, обновляем отображение
            if self.current_chat == from_user:
                self.root.after(0, self.main_window.clear_messages)
                self.message_bubbles.clear()
                
                # Сбрасываем параметры пагинации (с проверкой)
                if hasattr(self, 'message_offset') and from_user in self.message_offset:
                    self.message_offset[from_user] = 0
                if hasattr(self, 'has_more_messages') and from_user in self.has_more_messages:
                    self.has_more_messages[from_user] = False
            
            # Сохраняем пустую историю
            self.save_chat_history(from_user)
            
            # Системное сообщение
            self.root.after(0, lambda: self.add_system_message(
                f"Чат с {from_user} был очищен собеседником"
            ))
            
            print(f"✅ Чат с {from_user} очищен по команде")
            
            # Отправляем подтверждение
            self.network.send({
                'type': 'clear_chat_received',
                'to': from_user,
                'clear_id': clear_id
            })
    
    # ===== МЕТОДЫ ДЛЯ ЧАТА =====
    def refresh_current_chat(self):
        """Обновление текущего чата"""
        if self.current_chat:
            self.main_window.clear_messages()
            self.message_bubbles.clear()
            if self.current_chat in self.messages:
                for msg in self.messages[self.current_chat]:
                    self.main_window.display_message(self.current_chat, msg, self)
                    
                    # Регистрируем сообщение в статус-менеджере
                    if msg['from'] == self.username:
                        message_id = msg.get('message_id')
                        if message_id:
                            self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
    
    def add_system_message(self, message, is_notification=False):
        """Добавление системного сообщения"""
        # Если есть виртуальный список, добавляем через него
        if hasattr(self.main_window, 'virtual_list'):
            # Создаем специальное сообщение для системы
            system_msg = {
                'from': 'system',
                'type': 'system',
                'message': message,
                'timestamp': datetime.now().isoformat(),
                'message_id': f"sys_{int(time.time())}"
            }
            self.main_window.virtual_list.add_new_message(system_msg)
        else:
            # Старый способ (на всякий случай)
            msg_frame = ttk.Frame(self.main_window.scrollable_frame)
            msg_frame.pack(fill=tk.X, pady=2, padx=5)
            
            color = self.ui_settings.colors['system']
            font = self.ui_settings.small_font
            
            label = ttk.Label(msg_frame, text=message, foreground=color, font=font)
            label.pack()
        
        if self.ui_settings.auto_scroll:
            self.main_window.scroll_to_bottom()
    
    def show_image(self, image_data, filename):
        """Показать изображение"""
        ImageViewer(self.root, image_data, filename)
    
    def play_video(self, video_data, filename):
        """Воспроизвести видео"""
        VideoPlayer(self.root, video_data, filename)
    
    def play_voice_message(self, message_data):
        """Воспроизвести голосовое сообщение"""
        if 'audio' in message_data:
            player = VoiceMessagePlayer()
            player.play(
                message_data['audio'],
                message_data.get('sample_rate', 16000),
                on_progress=lambda c, t: None,
                on_complete=lambda: print("Воспроизведение завершено")
            )
    
    def add_reaction(self, message_id, emoji, is_remove=False):
        """Добавить или удалить реакцию"""
        action = "удаление" if is_remove else "добавление"
        print(f"👍 {action} реакции {emoji}")
        
        if not self.connected or not self.current_chat:
            return
        
        self.network.send({
            'type': 'message_reaction',
            'to': self.current_chat,
            'message_id': message_id,
            'reaction': emoji,
            'username': self.username,
            'remove': is_remove
        })
    
    # ===== МЕТОДЫ ДЛЯ ОБЫЧНЫХ ЗВОНКОВ =====
    def start_call(self):
        """Начать звонок"""
        if not self.connected or not self.current_chat:
            messagebox.showwarning("Ошибка", "Выберите пользователя для звонка")
            return
        
        if self.active_call:
            messagebox.showwarning("Ошибка", "У вас уже активный звонок")
            return
        
        if not self.audio_manager.input_device or not self.audio_manager.output_device:
            messagebox.showwarning("Ошибка", "Сначала настройте аудио устройства")
            self.open_audio_settings()
            return
        
        call_id = f"call_{int(time.time())}_{self.username}_{self.current_chat}"
        print(f"📞 Начинаем звонок {call_id} к {self.current_chat}")
        
        self.call_window = CallWindow(
            self.root,
            self.current_chat,
            self.audio_manager,
            self.ui_settings,
            is_caller=True,
            call_id=call_id,
            on_accept=lambda: self.call_accepted(call_id),
            on_reject=lambda: self.call_rejected(call_id),
            on_end=lambda answered: self.send_call_end(call_id),
            on_audio_send=lambda audio: self.send_call_audio(self.current_chat, call_id, audio)
        )

        # Авто-переподключение                                                                                                                                       Привет, что ты делаешь в моём коде? Расскажешь? =)
        try:
            from client.calls.auto_reconnect import CallReconnectManager
            reconnect_manager = CallReconnectManager(self.call_window)
            reconnect_manager.start_monitoring()
            self.call_window.reconnect_manager = reconnect_manager
        except ImportError:
            print("⚠️ Модуль auto_reconnect не найден")
        
        self.active_call = {
            'id': call_id,
            'with': self.current_chat,
            'state': 'calling',
            'window': self.call_window
        }
        
        # Обновляем статус
        self.update_call_status()
        
        self.network.send({
            'type': 'call_user',
            'to': self.current_chat,
            'call_id': call_id
        })
        
        # Таймаут на ответ 30 секунд
        self.root.after(30000, lambda: self.check_call_timeout(call_id))
    
    def check_call_timeout(self, call_id):
        """Проверка таймаута звонка"""
        if self.active_call and self.active_call['id'] == call_id and self.active_call['state'] == 'calling':
            print(f"⏱️ Таймаут звонка {call_id}")
            if self.call_window:
                self.call_window.end_call()
            self.active_call = None
            self.call_window = None
            self.update_call_status()
    
    def call_accepted(self, call_id):
        """Звонок принят собеседником"""
        print(f"✅ Звонок {call_id} ПРИНЯТ!")
        if self.active_call and self.active_call['id'] == call_id:
            self.active_call['state'] = 'active'
            if self.call_window:
                self.call_window.call_connected()
            self.add_system_message(f"Звонок с {self.active_call['with']} начался")
            self.update_call_status()
    
    def call_rejected(self, call_id):
        """Звонок отклонен"""
        print(f"❌ Звонок {call_id} ОТКЛОНЕН")
        if self.active_call and self.active_call['id'] == call_id:
            self.add_system_message(f"{self.active_call['with']} отклонил звонок")
            self.active_call = None
            self.call_window = None
            self.update_call_status()
    
    def call_ended(self, call_id, answered):
        """Звонок завершен (по сигналу от сервера)"""
        print(f"📴 Звонок {call_id} ЗАВЕРШЕН")
        
        if self.active_call and self.active_call['id'] == call_id:
            if answered:
                self.add_system_message(f"Звонок с {self.active_call['with']} завершен")
            
            if self.call_window:
                try:
                    self.call_window.cleanup()
                    self.call_window.window.destroy()
                except:
                    pass
                self.call_window = None
            
            self.active_call = None
            self.incoming_call = None
            self.update_call_status()
            print(f"✅ Состояние звонка сброшено")
    
    def send_call_audio(self, to_user, call_id, audio_base64):
        """Отправка аудио во время звонка"""
        if self.connected and self.network.websocket and self.active_call:
            self.network.send({
                'type': 'call_audio',
                'to': to_user,
                'call_id': call_id,
                'audio': audio_base64
            })
    
    def send_call_end(self, call_id):
        """Отправить сигнал о завершении звонка на сервер"""
        if self.connected and self.network.websocket and self.active_call:
            print(f"📤 Отправка сигнала завершения звонка {call_id}")
            self.network.send({
                'type': 'call_end',
                'call_id': call_id
            })
    
    def receive_call_audio(self, from_user, call_id, audio_base64):
        """Получение аудио во время звонка"""
        if self.call_window and self.call_window.call_id == call_id:
            self.call_window.receive_audio(audio_base64)
    
    def update_call_status(self):
        """Обновление статуса звонка в интерфейсе"""
        if self.active_call:
            self.main_window.update_call_status(True, self.active_call['with'])
        else:
            self.main_window.update_call_status(False)
    
    def answer_call(self, from_user, call_id):
        """Ответить на входящий звонок"""
        print(f"📞 Входящий звонок от {from_user} (ID: {call_id})")

        # Уведомление о входящем звонке
        self.show_notification(
            "📞 Входящий звонок",
            f"Звонок от {from_user}",
            "warning",
            10000  # Дольше обычного
        )
        
        if self.active_call:
            print(f"⚠️ Уже есть активный звонок, отклоняем входящий")
            self.network.send({
                'type': 'call_answer',
                'to': from_user,
                'call_id': call_id,
                'answer': 'reject'
            })
            return
        
        if not self.audio_manager.input_device or not self.audio_manager.output_device:
            print(f"⚠️ Аудио не настроено, отклоняем звонок")
            messagebox.showwarning("Ошибка", "Сначала настройте аудио устройства")
            self.open_audio_settings()
            self.network.send({
                'type': 'call_answer',
                'to': from_user,
                'call_id': call_id,
                'answer': 'reject'
            })
            return
        
        self.incoming_call = {
            'from': from_user,
            'id': call_id
        }
        
        self.call_window = CallWindow(
            self.root,
            from_user,
            self.audio_manager,
            self.ui_settings,
            is_caller=False,
            call_id=call_id,
            on_accept=lambda: self.accept_incoming_call(call_id),
            on_reject=lambda: self.reject_incoming_call(call_id),
            on_end=lambda answered: self.send_call_end(call_id),
            on_audio_send=lambda audio: self.send_call_audio(from_user, call_id, audio)
        )
        # Авто-переподключение
        from client.calls.auto_reconnect import enable_auto_reconnect
        enable_auto_reconnect(
            call_window=self.call_window,
            network=self.network,
            username=self.username,
            call_id=call_id
        )
    
    def accept_incoming_call(self, call_id):
        """Принять входящий звонок"""
        print(f"✅ Принимаем звонок {call_id}")
        
        if self.incoming_call and self.incoming_call['id'] == call_id:
            from_user = self.incoming_call['from']
            
            self.active_call = {
                'id': call_id,
                'with': from_user,
                'state': 'active',
                'window': self.call_window
            }
            
            self.update_call_status()
            
            self.network.send({
                'type': 'call_answer',
                'to': from_user,
                'call_id': call_id,
                'answer': 'accept'
            })
            
            print(f"📤 Отправлено подтверждение принятия звонка {from_user}")
            self.incoming_call = None
    
    def reject_incoming_call(self, call_id):
        """Отклонить входящий звонок"""
        print(f"❌ Отклоняем звонок {call_id}")
        
        if self.incoming_call and self.incoming_call['id'] == call_id:
            from_user = self.incoming_call['from']
            
            self.network.send({
                'type': 'call_answer',
                'to': from_user,
                'call_id': call_id,
                'answer': 'reject'
            })
            
            self.incoming_call = None
            self.call_window = None
            self.update_call_status()

    # ===== НОВАЯ СИСТЕМА ГРУППОВЫХ ЗВОНКОВ =====
    def init_group_system(self):
        """Инициализация новой системы групповых звонков"""
        if not hasattr(self, 'group_manager') or self.group_manager is None:
            from client.calls.group import GroupCallManager
            self.group_manager = GroupCallManager(
                self.root,
                self.username,
                self.audio_manager,
                self.ui_settings,
                self.network
            )
            self.group_manager._update_counter = self.update_group_counter
            self.network.set_group_handler(self.group_manager.handle)
            print("✅ Новая система групповых звонков инициализирована")
    
    def update_group_counter(self):
        """Обновить счетчик комнат"""
        if hasattr(self, 'main_window') and self.group_manager:
            count = self.group_manager.get_rooms_count()
            self.main_window.update_active_rooms(count)
    
    def create_group_room_new(self):
        """Создать комнату (новая система)"""
        print("🔵 create_group_room_new ВЫЗВАН")
        self.init_group_system()
        if self.group_manager:
            room = self.group_manager.create_room()
            if room:
                self.add_system_message(f"✅ Создана комната {room}")
                self.update_group_counter()
    
    def join_group_room_new(self):
        """Присоединиться к комнате (новая система)"""
        print("🔵 join_group_room_new ВЫЗВАН")
        self.init_group_system()
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Присоединиться к комнате")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Имя комнаты:").pack(pady=10)
        room_entry = ttk.Entry(dialog, width=30)
        room_entry.pack(pady=5)
        room_entry.focus()
        
        def join():
            room = room_entry.get().strip()
            if room:
                result = self.group_manager.join_room(room)
                if result:
                    self.add_system_message(f"✅ Присоединились к комнате {room}")
                    self.update_group_counter()
                dialog.destroy()
        
        ttk.Button(dialog, text="Присоединиться", command=join).pack(pady=10)
        room_entry.bind('<Return>', lambda e: join())
    
    def sync_group_rooms(self):
        """Синхронизировать список комнат"""
        self.init_group_system()
        self.group_manager.force_sync()
    
    # ===== ГОЛОСОВЫЕ СООБЩЕНИЯ =====
    def record_voice(self):
        """Запись голосового сообщения"""
        if not self.connected or not self.current_chat:
            messagebox.showwarning("Ошибка", "Выберите пользователя")
            return
        
        if not self.audio_manager.input_device:
            messagebox.showwarning("Ошибка", "Сначала настройте микрофон")
            self.open_audio_settings()
            return
        
        VoiceRecorder(self.root, self.audio_manager, self.ui_settings, self.send_voice_message)
    
    def send_voice_message(self, audio_base64, duration, sample_rate):
        """Отправка голосового сообщения"""
        if duration < 1:
            messagebox.showinfo("Инфо", "Сообщение слишком короткое")
            return
        
        message_id = f"voice_{int(time.time())}_{self.username}"
        
        # Создаем данные сообщения
        msg_data = {
            'from': self.username,
            'type': 'voice',
            'duration': duration,
            'sample_rate': sample_rate,
            'audio': audio_base64,
            'timestamp': datetime.now().isoformat(),
            'message_id': message_id,
            'reactions': {}
        }
        
        self._add_local_message(message_id, msg_data)
        
        # Затем отправляем
        self.network.send({
            'type': 'voice_message',
            'to': self.current_chat,
            'audio': audio_base64,
            'duration': duration,
            'sample_rate': sample_rate,
            'message_id': message_id,
            'timestamp': datetime.now().isoformat()
        })
        
        print(f"🎤 Голосовое сообщение {message_id} отправлено")

    # ==================== АУДИОФАЙЛЫ ====================
    def send_audio_file_dialog(self):
        """Диалог отправки аудиофайла"""
        if not self.connected or not self.current_chat:
            messagebox.showwarning("Ошибка", "Выберите пользователя")
            return
        
        file_path = filedialog.askopenfilename(
            title="Выберите аудиофайл",
            filetypes=[
                ("Аудиофайлы", "*.mp3 *.wav *.flac *.aac *.ogg *.m4a *.ape"),
                ("MP3 файлы", "*.mp3"),
                ("WAV файлы", "*.wav"),
                ("FLAC файлы", "*.flac"),
                ("Все файлы", "*.*")
            ]
        )
        
        if not file_path:
            return
        
        file_size = os.path.getsize(file_path)
        if file_size > 50 * 1024 * 1024:  # 50 МБ максимум для аудио
            messagebox.showerror("Ошибка", "Аудиофайл слишком большой (макс. 50 МБ)")
            return
        
        # Запускаем отправку в отдельном потоке
        threading.Thread(target=self._send_audio_file_simple,
                        args=(file_path, file_size),
                        daemon=True).start()
    
    def _send_audio_file_simple(self, file_path, file_size):
        """Простая отправка аудиофайла"""
        try:
            filename = os.path.basename(file_path)
            message_id = f"audio_{int(time.time())}_{self.username}"
            
            print(f"📤 Чтение аудиофайла: {filename}")
            
            # Читаем файл
            with open(file_path, 'rb') as f:
                file_data = f.read()
            
            # Кодируем в base64
            file_base64 = base64.b64encode(file_data).decode('utf-8')
            
            print(f"📤 Отправка аудиофайла: {filename}, размер base64: {len(file_base64)} символов")
            
            # Создаем данные сообщения
            msg_data = {
                'from': self.username,
                'type': 'audio_file',
                'filename': filename,
                'file_size': file_size,
                'audio_data': file_base64,
                'timestamp': datetime.now().isoformat(),
                'message_id': message_id,
                'reactions': {}
            }
            
            # ВАЖНО: Сначала сохраняем локально
            self._add_local_message(message_id, msg_data)
            
            # Затем отправляем
            self.network.send({
                'type': 'audio_file_message',
                'to': self.current_chat,
                'filename': filename,
                'file_size': file_size,
                'audio_data': file_base64,
                'timestamp': datetime.now().isoformat(),
                'message_id': message_id
            })
            
            print(f"✅ Аудиофайл {filename} отправлен, ID: {message_id}")
            
        except Exception as e:
            print(f"❌ Ошибка отправки аудиофайла: {e}")
            import traceback
            traceback.print_exc()
            self.root.after(0, lambda: messagebox.showerror("Ошибка", 
                           f"Не удалось отправить аудиофайл:\n{str(e)}"))

    def _send_audio_file_large(self, file_path, filename, file_size, message_id, chunk_size):
        """Отправка большого аудиофайла чанками"""
        total_chunks = (file_size + chunk_size - 1) // chunk_size
        
        print(f"📦 Отправка аудиофайла чанками: {total_chunks} частей")
        
        # Создаем данные сообщения (без аудиоданных)
        msg_data = {
            'from': self.username,
            'type': 'audio_file',
            'filename': filename,
            'file_size': file_size,
            'timestamp': datetime.now().isoformat(),
            'message_id': message_id,
            'reactions': {},
            'is_chunked': True,
            'audio_data': None  # Данные будут добавлены позже
        }
        
        # Добавляем сообщение локально (без данных)
        if self.current_chat not in self.messages:
            self.messages[self.current_chat] = []
        
        self.messages[self.current_chat].append(msg_data)
        self.root.after(0, lambda: self.main_window.display_message(self.current_chat, msg_data, self))
        
        # Отправляем информацию о файле
        self.network.send({
            'type': 'audio_file_info',
            'to': self.current_chat,
            'filename': filename,
            'file_size': file_size,
            'total_chunks': total_chunks,
            'file_id': message_id,
            'timestamp': datetime.now().isoformat()
        })
        
        # Отправляем чанки
        with open(file_path, 'rb') as f:
            for i in range(total_chunks):
                chunk = f.read(chunk_size)
                encoded = base64.b64encode(chunk).decode('utf-8')
                
                self.network.send({
                    'type': 'audio_file_chunk',
                    'to': self.current_chat,
                    'file_id': message_id,
                    'chunk_index': i,
                    'data': encoded,
                    'is_last': (i == total_chunks - 1)
                })
                
                # Обновляем прогресс
                current = i + 1
                progress_text = f"Отправка аудио: {current}/{total_chunks}"
                self.root.after(0, lambda c=current, t=total_chunks: 
                               self.main_window.update_progress(progress_text, t, c))
                
                # Небольшая задержка между чанками
                time.sleep(0.05)
        
        self.root.after(0, self.main_window.hide_progress)
        print(f"✅ Аудиофайл {filename} отправлен ({total_chunks} чанков)")
    
    def play_audio_file(self, message_data):
        """Воспроизвести аудиофайл в системном плеере"""
        try:
            from client.media.audio_player import AudioFilePlayer
            
            print(f"▶️ Воспроизведение аудиофайла")
            
            if message_data is None:
                messagebox.showerror("Ошибка", "Данные аудиофайла отсутствуют")
                return
            
            if 'audio_data' not in message_data:
                print(f"❌ Нет ключа 'audio_data' в message_data")
                print(f"   Доступные ключи: {list(message_data.keys())}")
                messagebox.showerror("Ошибка", "Данные аудиофайла отсутствуют")
                return
            
            audio_data = message_data['audio_data']
            if audio_data is None:
                messagebox.showerror("Ошибка", "Данные аудиофайла отсутствуют")
                return
            
            # Проверяем, что данные не пустые
            if len(audio_data) == 0:
                messagebox.showerror("Ошибка", "Данные аудиофайла пусты")
                return
            
            filename = message_data.get('filename', 'audio.mp3')
            
            print(f"✅ Запуск системного плеера для: {filename}")
            print(f"   Размер данных: {len(audio_data)} символов")
            
            # Создаем плеер (он сам откроет файл в системном плеере)
            player = AudioFilePlayer(
                self.root,
                audio_data,
                filename
            )
            
        except ImportError as e:
            print(f"❌ Ошибка импорта AudioFilePlayer: {e}")
            messagebox.showerror("Ошибка", 
                               f"Не удалось загрузить модуль аудиоплеера.\n"
                               f"Убедитесь, что файл client/media/audio_player.py существует.")
        except Exception as e:
            print(f"❌ Ошибка при воспроизведении аудиофайла: {e}")
            import traceback
            traceback.print_exc()
            messagebox.showerror("Ошибка", f"Не удалось воспроизвести аудиофайл:\n{str(e)}")

    # ===== ФАЙЛЫ =====
    def send_file_dialog(self, file_type):
        """Диалог отправки файла"""
        if not self.connected or not self.current_chat:
            messagebox.showwarning("Ошибка", "Выберите пользователя")
            return
        
        if file_type == 'audio':
            self.send_audio_file_dialog()
            return
        
        if file_type == 'image':
            file_path = filedialog.askopenfilename(
                title="Выберите изображение",
                filetypes=[("Изображения", "*.png *.jpg *.jpeg *.gif *.bmp")]
            )
        elif file_type == 'video':
            file_path = filedialog.askopenfilename(
                title="Выберите видео",
                filetypes=[("Видео", "*.mp4 *.avi *.mov *.mkv")]
            )
        else:
            file_path = filedialog.askopenfilename(
                title="Выберите файл",
                filetypes=[("Все файлы", "*.*")]
            )
        
        if not file_path:
            return
        
        file_size = os.path.getsize(file_path)
        if file_size > 10 * 1024 * 1024 * 1024:
            messagebox.showerror("Ошибка", "Файл слишком большой (макс. 10 ГБ)")
            return
        
        threading.Thread(target=self.send_file_thread,
                        args=(file_path, file_type, file_size),
                        daemon=True).start()
    
    def send_file_thread(self, file_path, file_type, file_size):
        """Отправка файла в отдельном потоке"""
        try:
            file_id = hashlib.md5(f"{file_path}{time.time()}".encode()).hexdigest()
            filename = os.path.basename(file_path)
            message_id = f"{file_type}_{int(time.time())}_{self.username}"
            
            print(f"📤 Начало отправки {file_type}: {filename} ({file_size} bytes)")
            
            # ===== ИЗОБРАЖЕНИЯ =====
            if file_type == 'image':
                with open(file_path, 'rb') as f:
                    file_data = f.read()
                
                file_base64 = base64.b64encode(file_data).decode('utf-8')
                
                # Создаем данные сообщения
                msg_data = {
                    'from': self.username,
                    'type': 'image',
                    'image_data': file_base64,
                    'filename': filename,
                    'file_size': file_size,
                    'timestamp': datetime.now().isoformat(),
                    'message_id': message_id,
                    'reactions': {}
                }
                
                # ВАЖНО: Сначала сохраняем локально
                self._add_local_message(message_id, msg_data)
                
                # Затем отправляем
                self.network.send({
                    'type': 'image_message',
                    'to': self.current_chat,
                    'filename': filename,
                    'file_size': file_size,
                    'image': file_base64,
                    'timestamp': datetime.now().isoformat(),
                    'message_id': message_id
                })
                
                print(f"🖼️ Изображение {filename} отправлено")
                return
            
            # ===== ВИДЕО =====
            elif file_type == 'video':
                with open(file_path, 'rb') as f:
                    file_data = f.read()
                
                file_base64 = base64.b64encode(file_data).decode('utf-8')
                
                # Создаем данные сообщения
                msg_data = {
                    'from': self.username,
                    'type': 'video',
                    'video_data': file_base64,
                    'filename': filename,
                    'file_size': file_size,
                    'timestamp': datetime.now().isoformat(),
                    'message_id': message_id,
                    'reactions': {}
                }
                
                # ВАЖНО: Сначала сохраняем локально
                self._add_local_message(message_id, msg_data)
                
                # Затем отправляем
                self.network.send({
                    'type': 'video_message',
                    'to': self.current_chat,
                    'filename': filename,
                    'file_size': file_size,
                    'video': file_base64,
                    'timestamp': datetime.now().isoformat(),
                    'message_id': message_id
                })
                
                print(f"🎥 Видео {filename} отправлено")
                return
            
            # ===== ОБЫЧНЫЕ ФАЙЛЫ (чанками) =====
            else:
                # ОПТИМИЗИРУЕМ размер чанка в зависимости от размера файла
                if file_size > 5e9:  # > 5 ГБ
                    chunk_size = 5 * 1024 * 1024  # 5 МБ (было 20)
                elif file_size > 1e9:  # > 1 ГБ
                    chunk_size = 2 * 1024 * 1024  # 2 МБ (было 10)
                elif file_size > 100e6:  # > 100 МБ
                    chunk_size = 1 * 1024 * 1024  # 1 МБ (было 5)
                else:
                    chunk_size = 512 * 1024        # 512 КБ для маленьких файлов
                
                total_chunks = math.ceil(file_size / chunk_size)
                
                print(f"📦 Отправка файла чанками: {total_chunks} частей по {chunk_size/1024:.0f} КБ")
                
                # Создаем запись о передаче
                self.file_transfers[file_id] = {
                    'filename': filename,
                    'total_chunks': total_chunks,
                    'sent_chunks': 0,
                    'file_size': file_size,
                    'from': self.username,
                    'file_type': 'file',
                    'start_time': time.time()
                }
                
                # Создаем локальное сообщение (без данных)
                msg_data = {
                    'from': self.username,
                    'type': 'file',
                    'message': f"[Файл: {filename}]",
                    'filename': filename,
                    'file_size': file_size,
                    'timestamp': datetime.now().isoformat(),
                    'message_id': message_id,
                    'reactions': {},
                    'file_id': file_id,
                    'total_chunks': total_chunks
                }
                
                # Добавляем локально
                if self.current_chat not in self.messages:
                    self.messages[self.current_chat] = []
                if self.current_chat not in self.all_messages:
                    self.all_messages[self.current_chat] = []
                
                self.messages[self.current_chat].append(msg_data)
                self.all_messages[self.current_chat].append(msg_data)
                
                # Отображаем в интерфейсе
                self.root.after(0, lambda: self.main_window.display_message(self.current_chat, msg_data, self))
                
                # Отправляем информацию о файле
                self.network.send({
                    'type': 'file_info',
                    'to': self.current_chat,
                    'filename': filename,
                    'file_size': file_size,
                    'total_chunks': total_chunks,
                    'file_id': file_id,
                    'file_type': 'file',
                    'message_id': message_id
                })
                
                # Небольшая пауза после отправки информации
                time.sleep(0.5)
                
                # Отправляем чанки с увеличенными задержками
                with open(file_path, 'rb') as f:
                    for i in range(total_chunks):
                        # Проверяем, не разорвано ли соединение
                        if not self.network.connected:
                            print(f"❌ Соединение потеряно при отправке чанка {i+1}")
                            break
                        
                        chunk = f.read(chunk_size)
                        encoded = base64.b64encode(chunk).decode('utf-8')
                        
                        self.network.send({
                            'type': 'file_chunk',
                            'to': self.current_chat,
                            'file_id': file_id,
                            'chunk_index': i,
                            'data': encoded,
                            'is_last': (i == total_chunks - 1)
                        })
                        
                        # Обновляем прогресс
                        current = i + 1
                        self.root.after(0, lambda c=current, t=total_chunks: 
                                       self.main_window.update_progress(f"Отправка: {c}/{t}", t, c))
                        
                        # ДИНАМИЧЕСКАЯ ЗАДЕРЖКА в зависимости от размера чанка
                        if chunk_size > 1024 * 1024:  # > 1 МБ
                            time.sleep(0.1)
                        elif chunk_size > 512 * 1024:  # > 512 КБ
                            time.sleep(0.05)
                        else:
                            time.sleep(0.02)
                        
                        # Каждые 10 чанков делаем паузу побольше
                        if i % 10 == 9:
                            print(f"⏳ Пауза после 10 чанков...")
                            time.sleep(0.5)
                
                # Обновляем статус отправки
                self.file_transfers[file_id]['sent_chunks'] = total_chunks
                
                self.root.after(0, self.main_window.hide_progress)
                self.save_chat_history(self.current_chat)
                
                print(f"✅ Файл {filename} отправлен ({total_chunks} чанков)")
            
        except Exception as e:
            print(f"❌ Ошибка отправки файла: {e}")
            import traceback
            traceback.print_exc()
            self.root.after(0, lambda: messagebox.showerror("Ошибка", 
                           f"Не удалось отправить файл:\n{str(e)}"))
            self.root.after(0, self.main_window.hide_progress)

    async def assemble_file(self, file_id):
        """Сборка файла из чанков"""
        print(f"\n📦 СБОРКА ФАЙЛА {file_id}")
        
        if file_id not in self.file_transfers:
            print(f"❌ Файл {file_id} не найден в transfers")
            return
        
        transfer = self.file_transfers[file_id]
        from_user = transfer['from']
        filename = transfer['filename']
        total_chunks = transfer['total_chunks']
        received_chunks = transfer['received_chunks']
        
        print(f"   Файл: {filename}")
        print(f"   От: {from_user}")
        print(f"   Всего чанков: {total_chunks}")
        
        # Проверяем, все ли чанки получены
        missing_chunks = []
        for i, chunk in enumerate(received_chunks):
            if chunk is None:
                missing_chunks.append(i)
        
        if missing_chunks:
            print(f"❌ Отсутствуют чанки: {missing_chunks}")
            self.root.after(0, lambda: self.add_system_message(
                f"Ошибка получения файла: потеряны чанки {missing_chunks}"
            ))
            return
        
        print(f"✅ Все чанки получены, начинаем сборку...")
        
        try:
            # Собираем все чанки
            file_data = b''
            for i, chunk in enumerate(received_chunks):
                print(f"   Обработка чанка {i+1}/{total_chunks}")
                if chunk:
                    try:
                        chunk_data = base64.b64decode(chunk)
                        file_data += chunk_data
                        print(f"      Декодировано {len(chunk_data)} байт")
                    except Exception as e:
                        print(f"   ❌ Ошибка декодирования чанка {i}: {e}")
                        return
            
            print(f"✅ Файл собран, общий размер: {len(file_data)} байт")
            
            # Определяем папку для сохранения
            file_type = transfer.get('file_type', 'unknown')
            if file_type.startswith('image'):
                save_dir = 'downloads/images'
            elif file_type.startswith('video'):
                save_dir = 'downloads/videos'
            else:
                save_dir = 'downloads/files'
            
            os.makedirs(save_dir, exist_ok=True)
            
            # Генерируем имя файла
            name, ext = os.path.splitext(filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            save_filename = f"{name}_{timestamp}{ext}"
            save_path = os.path.join(save_dir, save_filename)
            
            print(f"💾 Сохраняем в: {save_path}")
            
            # Сохраняем файл
            with open(save_path, 'wb') as f:
                f.write(file_data)
            
            print(f"✅ Файл сохранён: {save_path}")
            
            # Кодируем в base64 для хранения в истории
            file_base64 = base64.b64encode(file_data).decode('utf-8')
            
            # Создаем сообщение
            if from_user not in self.messages:
                self.messages[from_user] = []
            if from_user not in self.all_messages:
                self.all_messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'file',
                'message': f"[Файл: {save_filename}]",
                'filename': save_filename,
                'file_path': save_path,
                'file_size': transfer['file_size'],
                'file_data': file_base64,  # Сохраняем для возможности скачать позже
                'timestamp': datetime.now().isoformat(),
                'reactions': {}
            }
            
            # Добавляем в историю
            self.messages[from_user].append(msg_data)
            self.all_messages[from_user].append(msg_data)
            print(f"✅ Сообщение добавлено в историю")
            
            # Отображаем, если это текущий чат
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            
            # Системное сообщение
            self.root.after(0, lambda: self.add_system_message(f"Файл получен: {filename}"))
            
            # Скрываем прогресс
            self.root.after(0, self.main_window.hide_progress)
            
            # Сохраняем историю
            self.save_chat_history(from_user)
            
            # Удаляем информацию о передаче
            del self.file_transfers[file_id]
            print(f"✅ Файл {filename} успешно обработан")
            
        except Exception as e:
            print(f"❌ Ошибка сборки файла: {e}")
            import traceback
            traceback.print_exc()
            self.root.after(0, self.main_window.hide_progress)

    def cleanup_old_transfers(self):
        """Очистка старых записей о передаче файлов"""
        print("🧹 Очистка старых передач файлов...")
        current_time = time.time()
        to_delete = []
        
        for file_id, transfer in self.file_transfers.items():
            # Если передача висит больше 5 минут, удаляем
            if 'start_time' in transfer and current_time - transfer['start_time'] > 300:
                to_delete.append(file_id)
            elif 'start_time' not in transfer:
                # Добавляем время начала, если его нет
                transfer['start_time'] = current_time
        
        for file_id in to_delete:
            del self.file_transfers[file_id]
            print(f"   🗑️ Удалена старая передача {file_id}")
        
        # Запускаем следующую очистку
        self.root.after(60000, self.cleanup_old_transfers)
    
    async def assemble_audio_file(self, file_id):
        """Сборка аудиофайла из чанков"""
        transfer = self.file_transfers[file_id]
        from_user = transfer['from']
        filename = transfer['filename']
        
        try:
            # Проверяем, не добавили ли уже сообщение
            if transfer.get('message_added', False):
                print(f"⚠️ Сообщение для файла {file_id} уже было добавлено")
                return
            
            # Собираем все чанки
            file_data = b''
            missing_chunks = []
            for i, chunk in enumerate(transfer['received_chunks']):
                if chunk:
                    file_data += base64.b64decode(chunk)
                else:
                    missing_chunks.append(i)
            
            if missing_chunks:
                print(f"❌ Отсутствуют чанки: {missing_chunks}")
                self.root.after(0, lambda: self.add_system_message(
                    f"Ошибка получения аудио: потеряны чанки {missing_chunks}"))
                return
            
            # Кодируем в base64 для хранения
            file_base64 = base64.b64encode(file_data).decode('utf-8')
            
            # Проверяем, не существует ли уже такое сообщение в истории
            if from_user in self.messages:
                for msg in self.messages[from_user]:
                    if msg.get('message_id') == file_id:
                        print(f"⚠️ Сообщение {file_id} уже существует в истории")
                        transfer['message_added'] = True
                        return
            
            # Создаем сообщение
            if from_user not in self.messages:
                self.messages[from_user] = []
            
            msg_data = {
                'from': from_user,
                'type': 'audio_file',
                'filename': filename,
                'file_size': transfer['file_size'],
                'audio_data': file_base64,
                'timestamp': datetime.now().isoformat(),
                'message_id': file_id,
                'reactions': {},
                'is_chunked': True
            }
            
            # Добавляем сообщение в историю
            self.messages[from_user].append(msg_data)
            transfer['message_added'] = True
            
            # Отображаем сообщение, если это текущий чат
            if self.current_chat == from_user:
                self.root.after(0, lambda: self.main_window.display_message(from_user, msg_data, self))
            
            # Скрываем прогресс
            self.root.after(0, self.main_window.hide_progress)
            
            # Сохраняем историю
            self.save_chat_history(from_user)
            
            print(f"✅ Аудиофайл {filename} собран из {transfer['total_chunks']} чанков")
            self.root.after(0, lambda: self.add_system_message(f"Аудиофайл получен: {filename}"))
            
        except Exception as e:
            print(f"❌ Ошибка сборки аудиофайла: {e}")
            import traceback
            traceback.print_exc()
            self.root.after(0, self.main_window.hide_progress)
            self.root.after(0, lambda: self.add_system_message(
                f"Ошибка получения аудио: {str(e)}"))
        finally:
            # Удаляем информацию о передаче
            if file_id in self.file_transfers:
                del self.file_transfers[file_id]
    
    # ===== ОЧИСТКА ЧАТА =====
    
    def clear_chat(self, only_self=True):
        """Очистка чата
        only_self=True - очистить только у себя
        only_self=False - очистить у обоих пользователей
        """
        if not self.current_chat:
            return
        
        # Подтверждение
        if only_self:
            result = messagebox.askyesno(
                "Очистка чата", 
                f"Очистить историю переписки с {self.current_chat} только у себя?\n\n"
                "Это действие нельзя отменить."
            )
        else:
            result = messagebox.askyesno(
                "Очистка чата", 
                f"Очистить историю переписки с {self.current_chat} у всех?\n\n"
                "Сообщения будут удалены у обоих пользователей.\n"
                "Это действие нельзя отменить."
            )
        
        if not result:
            return
        
        if only_self:
            # Очистка только локально
            self._clear_local_chat()
        else:
            # Отправка команды на сервер для очистки у обоих
            self._send_clear_command()
    
    def _clear_local_chat(self):
        """Очистка чата только локально"""
        if self.current_chat and self.current_chat in self.messages:
            # Очищаем все хранилища сообщений
            self.messages[self.current_chat] = []
            
            if self.current_chat in self.all_messages:
                self.all_messages[self.current_chat] = []
            
            # Очищаем отображение
            self.main_window.clear_messages()
            self.message_bubbles.clear()
            
            # Сохраняем пустую историю
            self.save_chat_history(self.current_chat)
            
            # Сбрасываем параметры пагинации (с проверкой наличия атрибутов)
            if hasattr(self, 'message_offset') and self.current_chat in self.message_offset:
                self.message_offset[self.current_chat] = 0
            if hasattr(self, 'has_more_messages') and self.current_chat in self.has_more_messages:
                self.has_more_messages[self.current_chat] = False
            
            # Системное сообщение
            self.add_system_message(f"Чат с {self.current_chat} очищен")
            
            print(f"🗑️ Чат с {self.current_chat} очищен локально")
    
    def _send_clear_command(self):
        """Отправка команды на очистку чата у обоих пользователей"""
        if not self.connected or not self.current_chat:
            return
        
        # Создаем уникальный ID для команды очистки
        clear_id = f"clear_{int(time.time())}_{self.username}"
        
        self.network.send({
            'type': 'clear_chat',
            'to': self.current_chat,
            'clear_id': clear_id,
            'from': self.username
        })
        
        # Очищаем локально
        self._clear_local_chat()
        
        print(f"🗑️ Отправлена команда очистки чата с {self.current_chat}")

    # ==== УВЕДОМЛЕНИЯ ====
    def init_notifications(self):
        """Инициализация системы уведомлений"""
        from client.ui.notifications import NotificationManager
        self.notifications = NotificationManager(self.root)
        print("✅ Система уведомлений инициализирована")
    
    def show_notification(self, title, message, notif_type="info", duration=3000):
        """Показать уведомление с проверкой наличия менеджера"""
        if hasattr(self, 'notifications') and self.notifications:
            self.notifications.notify(title, message, notif_type, duration)
        else:
            # Если уведомления не инициализированы, просто логируем
            print(f"🔔 [{notif_type}] {title}: {message}")
            
    # ===== НАСТРОЙКИ =====
    def open_ui_settings(self):
        """Открыть настройки интерфейса"""
        from client.ui.dialogs import UISettingsDialog
        
        def on_save():
            self.apply_ui_settings()
            self.settings_manager.save_chat_settings(self.ui_settings)
            messagebox.showinfo("Успех", "Настройки интерфейса сохранены!")
        
        UISettingsDialog(self.root, self.ui_settings, on_save)
    
    def open_audio_settings(self):
        """Открыть настройки аудио"""
        from client.ui.dialogs import AudioSettingsDialog
        
        def on_save(audio_manager):
            self.save_audio_settings(audio_manager)
        
        AudioSettingsDialog(self.root, self.audio_manager, on_save)
    
    def save_audio_settings(self, audio_manager):
        """Сохранение настроек аудио"""
        self.audio_manager = audio_manager
        self.settings_manager.save_audio_settings(audio_manager)
        messagebox.showinfo("Успех", "Настройки аудио сохранены!")
    
    def increase_font(self):
        """Увеличение шрифта"""
        current = self.ui_settings.main_font[1]
        if current < 20:
            self.ui_settings.main_font = (self.ui_settings.main_font[0], current + 1)
            self.ui_settings.bold_font = (self.ui_settings.main_font[0], current + 1, 'bold')
            self.ui_settings.small_font = (self.ui_settings.main_font[0], current - 1)
            self.apply_ui_settings()
    
    def decrease_font(self):
        """Уменьшение шрифта"""
        current = self.ui_settings.main_font[1]
        if current > 8:
            self.ui_settings.main_font = (self.ui_settings.main_font[0], current - 1)
            self.ui_settings.bold_font = (self.ui_settings.main_font[0], current - 1, 'bold')
            self.ui_settings.small_font = (self.ui_settings.main_font[0], current - 2)
            self.apply_ui_settings()
    
    def set_theme(self, theme_name):
        """Установка темы"""
        self.ui_settings.set_theme(theme_name)
        self.apply_ui_settings()
        self.settings_manager.save_chat_settings(self.ui_settings)
    
    def apply_ui_settings(self):
        """Применить настройки"""
        if hasattr(self, 'main_window'):
            self.main_window.refresh_ui()
        self.refresh_current_chat()
    
    def refresh_users(self):
        """Обновление списка пользователей"""
        if self.connected and self.network.websocket:
            self.network.send({'type': 'get_users'})

    def reconnect(self):
        """Переподключение к серверу"""
        print("🔄 Ручное переподключение...")
        
        # Обновляем статус
        self.main_window.update_connection_status("Переподключение...", "orange")
        
        # Блокируем чат
        self.main_window.disable_chat()
        
        # Сбрасываем состояние
        self.connected = False
        self.users = []
        self.current_chat = None
        self.messages = {}
        self.message_bubbles.clear()
        
        # Очищаем список пользователей
        self.main_window.update_users_list([])
        
        # Переподключаемся
        self.network.reconnect(self.username, self.on_connect_result)
    
    def show_help(self):
        """Показать помощь"""
        HelpWindow(self.root)
    
    def show_about(self):
        """Показать информацию"""
        AboutWindow(self.root)
    
    def show_emoji_picker(self):
        """Показать выбор эмодзи"""
        from client.ui.emoji_picker import EmojiPicker
        if not hasattr(self, 'emoji_picker_instance'):
            self.emoji_picker_instance = EmojiPicker(self.root, self.main_window.message_entry)
        x = self.root.winfo_pointerx()
        y = self.root.winfo_pointery()
        self.emoji_picker_instance.show(x, y)
    
    def on_disconnect(self):
        """При отключении сохраняем все настройки и историю"""
        # Сохраняем настройки
        self.settings_manager.save_audio_settings(self.audio_manager)
        self.settings_manager.save_chat_settings(self.ui_settings)
        
        # Сохраняем историю всех чатов
        for chat_user in self.messages:
            self.save_chat_history(chat_user)
        
        print("👋 Все данные сохранены")
