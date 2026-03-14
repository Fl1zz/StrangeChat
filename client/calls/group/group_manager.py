import tkinter as tk
from tkinter import messagebox
import uuid
from .group_call import GroupCallWindow

class GroupCallManager:
    """Менеджер групповых звонков"""
    
    def __init__(self, parent, username, audio_manager, ui_settings, network):
        self.parent = parent
        self.username = username
        self.audio_manager = audio_manager
        self.ui_settings = ui_settings
        self.network = network
        
        self.active_calls = {}  # room -> window
        self.known_rooms = {}   # room -> {'creator': creator, 'participants': []}
        
        self.network.set_group_handler(self.handle)
        print(f"📞 GroupManager инициализирован для {username}")
    
    def create_room(self):
        """Создать новую комнату"""
        if not self.audio_manager.input_device:
            messagebox.showwarning("Ошибка", "Сначала настройте микрофон")
            return None
        
        room = f"room_{uuid.uuid4().hex[:6]}"
        print(f"\n🎯 Создание комнаты: {room}")
        
        win = GroupCallWindow(
            self.parent, 
            self.username, 
            self.audio_manager, 
            self.ui_settings,
            room, 
            self.network, 
            self.on_leave, 
            self.on_end
        )
        win.set_creator(True)
        win.start()
        
        # Запускаем мониторинг соединения
        try:
            from client.calls.auto_reconnect import CallReconnectManager
            reconnect_manager = CallReconnectManager(win, self.network)
            reconnect_manager.start_monitoring()
            # Сохраняем менеджер для возможной остановки
            win.reconnect_manager = reconnect_manager
        except ImportError:
            print("⚠️ Модуль auto_reconnect не найден")
        
        self.active_calls[room] = win
        self.known_rooms[room] = {
            'creator': self.username,
            'participants': [self.username]
        }
        
        self.network.send({
            'type': 'group_create',
            'room': room,
            'from': self.username
        })
        
        self._update_counter()
        return room
    
    def join_room(self, room):
        """Присоединиться к комнате"""
        if not self.audio_manager.input_device:
            messagebox.showwarning("Ошибка", "Сначала настройте микрофон")
            return None
        
        if room in self.active_calls:
            messagebox.showwarning("Ошибка", "Вы уже в этой комнате")
            return None
        
        if room not in self.known_rooms:
            rooms = ', '.join(self.known_rooms.keys()) or 'нет'
            messagebox.showerror("Ошибка", f"Комната '{room}' не найдена\nДоступны: {rooms}")
            return None
        
        print(f"\n👤 Присоединение к {room}")
        print(f"   👥 Участники: {self.known_rooms[room]['participants']}")
        
        win = GroupCallWindow(
            self.parent, self.username, self.audio_manager, self.ui_settings,
            room, self.network, self.on_leave, self.on_end
        )
        
        is_creator = (self.known_rooms[room]['creator'] == self.username)
        win.set_creator(is_creator)
        
        # Добавляем существующих участников
        for p in self.known_rooms[room]['participants']:
            if p != self.username:
                win.add_participant(p)
        
        win.start()
        self.active_calls[room] = win
        
        # Добавляем себя в known_rooms если ещё не там
        if self.username not in self.known_rooms[room]['participants']:
            self.known_rooms[room]['participants'].append(self.username)
        
        self.network.send({
            'type': 'group_join',
            'room': room,
            'from': self.username
        })
        
        self._update_counter()
        return room
    
    def handle(self, data):
        """Обработка сообщений"""
        try:
            msg_type = data.get('type')
            
            if msg_type == 'group_created':
                room = data['room']
                creator = data['from']
                
                print(f"\n📢 Новая комната: {room} от {creator}")
                
                # Уведомление
                if hasattr(self, 'parent') and hasattr(self.parent, 'notification_manager'):
                    self.parent.notification_manager.notify(
                        "👥 Новая комната",
                        f"{creator} создал комнату {room}",
                        "info",
                        4000
                    )
                    
                self.known_rooms[room] = {
                    'creator': creator,
                    'participants': [creator]
                }
                self._update_counter()
            
            elif msg_type == 'group_user_joined':
                room = data['room']
                user = data['from']
                
                print(f"👤 {user} присоединился к {room}")
                
                if room in self.known_rooms:
                    if user not in self.known_rooms[room]['participants']:
                        self.known_rooms[room]['participants'].append(user)
                
                if room in self.active_calls:
                    self.active_calls[room].add_participant(user)
                self._update_counter()
            
            elif msg_type == 'group_user_left':
                room = data['room']
                user = data['from']
                
                print(f"👤 {user} покинул {room}")
                
                if room in self.known_rooms and user in self.known_rooms[room]['participants']:
                    self.known_rooms[room]['participants'].remove(user)
                
                if room in self.active_calls:
                    self.active_calls[room].remove_participant(user)
                self._update_counter()
            
            elif msg_type == 'group_audio':
                room = data['room']
                user = data['from']
                audio = data['audio']
                
                if room in self.active_calls and user != self.username:
                    self.active_calls[room].receive_audio(user, audio)
            
            elif msg_type == 'group_ended':
                room = data['room']
                
                print(f"\n📴 ПОЛУЧЕНО: group_ended для комнаты {room}")
                
                # Если мы в этой комнате, закрываем окно
                if room in self.active_calls:
                    print(f"   🚪 Закрываем окно комнаты {room}")
                    try:
                        self.active_calls[room].force_cleanup()
                    except Exception as e:
                        print(f"   ❌ Ошибка при закрытии окна: {e}")
                    finally:
                        # Удаляем из активных звонков в любом случае
                        if room in self.active_calls:
                            del self.active_calls[room]
                
                # Удаляем комнату из известных
                if room in self.known_rooms:
                    print(f"   🗑️ Удаляем комнату {room} из known_rooms")
                    del self.known_rooms[room]
                
                # Обновляем счетчик в главном окне
                self._update_counter()
                
                print(f"   ✅ Комната {room} полностью очищена")
            
            elif msg_type == 'get_group_rooms_response':
                # Обработка ответа на запрос списка комнат
                rooms = data.get('rooms', [])
                print(f"📋 Получен список комнат: {rooms}")
                # Здесь можно обновить known_rooms если нужно
            
            else:
                print(f"⚠️ Неизвестный тип группового сообщения: {msg_type}")
        
        except Exception as e:
            print(f"❌ Ошибка в handle: {e}")
            import traceback
            traceback.print_exc()
    
    def on_leave(self, room):
        """Выход из комнаты"""
        print(f"🚪 Выход из комнаты {room}")
        
        if room in self.active_calls:
            del self.active_calls[room]
        
        if room in self.known_rooms and self.username in self.known_rooms[room]['participants']:
            self.known_rooms[room]['participants'].remove(self.username)
        
        self.network.send({
            'type': 'group_leave',
            'room': room,
            'from': self.username
        })
        self._update_counter()
    
    def on_end(self, room):
        """Завершение звонка создателем"""
        print(f"❌ on_end вызван для комнаты {room}")
        
        # Отправляем команду на сервер
        print(f"   📤 Отправка group_end на сервер")
        self.network.send({
            'type': 'group_end',
            'room': room,
            'from': self.username
        })
        
        # Не удаляем комнату из active_calls и known_rooms здесь!
        # Дождемся подтверждения от сервера
    
    def _update_counter(self):
        """Обновить счетчик (для внешнего использования)"""
        pass
    
    def get_rooms_count(self):
        """Получить количество комнат"""
        return len(self.known_rooms)
    
    def force_sync(self):
        """Принудительная синхронизация"""
        print("🔄 Запрос синхронизации комнат")
        self.network.send({
            'type': 'get_group_rooms',
            'from': self.username
        })
