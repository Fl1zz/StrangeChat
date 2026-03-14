import asyncio
import json
import websockets
import base64
import os
import socket
import sys
from datetime import datetime
from auth_manager import AuthManager

# Создаем папки для хранения файлов
os.makedirs('server/uploads/images', exist_ok=True)
os.makedirs('server/uploads/videos', exist_ok=True)
os.makedirs('server/uploads/files', exist_ok=True)
os.makedirs('server/uploads/voice', exist_ok=True)
os.makedirs('server/uploads/temp', exist_ok=True)

# Хранилище активных пользователей
active_users = {}  # username -> {'websocket': websocket, ...}
websocket_to_user = {}  # websocket -> username

# Хранилище для обычных звонков
active_calls = {}  # call_id -> {'caller': user1, 'callee': user2, 'state': 'ringing/active'}

# Хранилище для групповых звонков
group_rooms = {}  # room_name -> {'creator': username, 'participants': [usernames]}

# Экземпляр AuthManager
auth_manager = AuthManager()

def get_local_ip():
    """Получение локального IP адреса"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        try:
            hostname = socket.gethostname()
            return socket.gethostbyname(hostname)
        except:
            return "127.0.0.1"

def get_all_ips():
    """Получение всех IP адресов"""
    ips = []
    hostname = socket.gethostname()
    ips.append(('Имя хоста', hostname))
    
    local_ip = get_local_ip()
    ips.append(('Локальный IP', local_ip))
    
    try:
        host_info = socket.gethostbyname_ex(hostname)
        for ip in host_info[2]:
            if ip != local_ip and not ip.startswith('127.'):
                ips.append((f'Доп. IP', ip))
    except:
        pass
    
    return ips

def check_port(port):
    """Проверить, свободен ли порт"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("0.0.0.0", port))
        sock.close()
        return True
    except:
        return False

def find_free_port(start_port=8765, max_attempts=10):
    """Найти свободный порт"""
    for port in range(start_port, start_port + max_attempts):
        if check_port(port):
            return port
    return None

def parse_arguments():
    """Парсинг аргументов командной строки"""
    port = 8765  # Порт по умолчанию
    
    if len(sys.argv) > 1:
        try:
            arg = sys.argv[1]
            if arg.isdigit():
                port = int(arg)
            elif arg.startswith('--port='):
                port = int(arg.split('=')[1])
            elif arg in ['-h', '--help']:
                print("=" * 60)
                print("СЕРВЕР МЕССЕНДЖЕРА - СПРАВКА")
                print("=" * 60)
                print("\nИспользование:")
                print("  python server.py [порт]")
                print("  python server.py --port=8765")
                print("\nПримеры:")
                print("  python server.py 8766     # Запуск на порту 8766")
                print("  python server.py --port=8888  # Запуск на порту 8888")
                print("\nПо умолчанию используется порт 8765")
                print("=" * 60)
                sys.exit(0)
        except:
            print(f"❌ Неверный формат порта. Используется порт по умолчанию: {port}")
    
    return port

async def check_connections():
    """Периодическая проверка активных соединений"""
    while True:
        await asyncio.sleep(30)  # Каждые 30 секунд
        dead_users = []
        
        for username, user_data in list(active_users.items()):
            try:
                # Отправляем пинг
                await user_data['websocket'].send(json.dumps({'type': 'ping'}))
            except:
                # Если не получилось - помечаем как "мёртвого"
                dead_users.append(username)
        
        # Удаляем мёртвые соединения
        for username in dead_users:
            if username in active_users:
                print(f"⚠️ Обнаружено мёртвое соединение: {username}")
                # Ищем websocket этого пользователя
                for ws, u in list(websocket_to_user.items()):
                    if u == username:
                        await unregister(ws)
                        break

async def register(websocket, username):
    """Регистрация нового пользователя"""
    if username in active_users:
        print(f"❌ Пользователь {username} уже на сервере")
        await websocket.send(json.dumps({
            'type': 'login_error',
            'message': 'Пользователь с таким именем уже на сервере'
        }))
        return False
    
    client_ip = websocket.remote_address[0]
    active_users[username] = {
        'websocket': websocket,
        'status': 'online',
        'ip': client_ip,
        'in_call': False,
        'current_call': None,
        'connected_at': datetime.now().isoformat()
    }
    websocket_to_user[websocket] = username
    print(f"✅ Пользователь {username} подключился (IP: {client_ip})")
    print(f"   Всего пользователей: {len(active_users)}")
    return True

async def unregister(websocket):
    """Удаление пользователя"""
    if websocket in websocket_to_user:
        username = websocket_to_user[websocket]
        
        # Завершаем активные обычные звонки
        user_data = active_users.get(username, {})
        if user_data.get('in_call') and user_data.get('current_call'):
            call_id = user_data['current_call']
            if call_id in active_calls:
                call = active_calls[call_id]
                other_user = call['caller'] if call['callee'] == username else call['callee']
                if other_user in active_users:
                    await send_to_user(other_user, {
                        'type': 'call_ended',
                        'reason': 'user_disconnected',
                        'from': username,
                        'call_id': call_id
                    })
                del active_calls[call_id]
        
        # Удаляем из групповых комнат
        for room_name, room_data in list(group_rooms.items()):
            if username in room_data['participants']:
                room_data['participants'].remove(username)
                # Оповещаем остальных
                for p in room_data['participants']:
                    if p in active_users:
                        await send_to_user(p, {
                            'type': 'group_user_left',
                            'room': room_name,
                            'from': username
                        })
                if not room_data['participants']:
                    del group_rooms[room_name]
        
        del active_users[username]
        del websocket_to_user[websocket]
        print(f"❌ Пользователь {username} отключился")
        print(f"   Осталось пользователей: {len(active_users)}")
        
        await broadcast({
            'type': 'user_left',
            'username': username
        }, exclude=websocket)

async def broadcast(message, exclude=None):
    """Отправка всем пользователям"""
    for username, user_data in active_users.items():
        if exclude and user_data['websocket'] == exclude:
            continue
        try:
            await user_data['websocket'].send(json.dumps(message))
        except Exception as e:
            print(f"Ошибка отправки {username}: {e}")

async def send_to_user(to_username, message):
    """Отправка конкретному пользователю"""
    if to_username in active_users:
        try:
            await active_users[to_username]['websocket'].send(json.dumps(message))
            return True
        except Exception as e:
            print(f"Ошибка отправки пользователю {to_username}: {e}")
            return False
    return False

async def broadcast_to_group(room_name, message, exclude=None):
    """Отправка всем участникам группы"""
    if room_name not in group_rooms:
        return
    
    for username in group_rooms[room_name]['participants']:
        if exclude and username == exclude:
            continue
        if username in active_users:
            try:
                await active_users[username]['websocket'].send(json.dumps(message))
            except:
                pass

async def handle_message(websocket, data):
    """Обработка сообщений"""
    from_user = websocket_to_user.get(websocket)
    if not from_user:
        return
    
    message_type = data.get('type')
    
    # Пропускаем пинги (не логируем их)
    if message_type not in ['ping', 'pong']:
        print(f"📨 Получено: {message_type} от {from_user}")
    
    # ===== ПИНГИ =====
    if message_type == 'pong':
        # Клиент ответил на пинг - ничего не делаем
        return
    
    # ===== ОБЫЧНЫЕ СООБЩЕНИЯ =====
    if message_type == 'get_users':
        users_list = list(active_users.keys())
        await websocket.send(json.dumps({
            'type': 'users_list',
            'users': users_list
        }))
    
    elif message_type == 'private_message':
        to_user = data.get('to')
        message = data.get('message')
        message_id = data.get('message_id')
        
        if to_user and message and message_id:
            success = await send_to_user(to_user, {
                'type': 'private_message',
                'from': from_user,
                'message': message,
                'message_id': message_id,
                'timestamp': datetime.now().isoformat()
            })
            
            if success:
                await websocket.send(json.dumps({
                    'type': 'message_sent',
                    'to': to_user,
                    'message_id': message_id
                }))
            else:
                await websocket.send(json.dumps({
                    'type': 'message_error',
                    'message_id': message_id,
                    'error': 'Пользователь не найден'
                }))
    
    elif message_type == 'message_delivered':
        to_user = data.get('to')
        message_id = data.get('message_id')
        
        if to_user and message_id:
            await send_to_user(to_user, {
                'type': 'message_delivered',
                'message_id': message_id,
                'from': from_user
            })
    
    elif message_type == 'message_read':
        to_user = data.get('to')
        message_id = data.get('message_id')
        
        if to_user and message_id:
            await send_to_user(to_user, {
                'type': 'message_read',
                'message_id': message_id,
                'from': from_user
            })
    
    elif message_type == 'message_reaction':
        to_user = data.get('to')
        message_id = data.get('message_id')
        reaction = data.get('reaction')
        username = data.get('username')
        is_remove = data.get('remove', False)
        
        if to_user and message_id and reaction and username:
            await send_to_user(to_user, {
                'type': 'message_reaction',
                'from': from_user,
                'message_id': message_id,
                'reaction': reaction,
                'username': username,
                'remove': is_remove
            })
    
    # ===== ОБЫЧНЫЕ ЗВОНКИ =====
    elif message_type == 'call_user':
        to_user = data.get('to')
        call_id = data.get('call_id')
        
        if to_user not in active_users:
            await websocket.send(json.dumps({
                'type': 'call_error',
                'message': 'Пользователь не найден',
                'call_id': call_id
            }))
            return
        
        if active_users[to_user].get('in_call'):
            await websocket.send(json.dumps({
                'type': 'call_error',
                'message': 'Пользователь уже разговаривает',
                'call_id': call_id
            }))
            return
        
        active_calls[call_id] = {
            'caller': from_user,
            'callee': to_user,
            'state': 'ringing',
            'start_time': datetime.now().isoformat()
        }
        
        active_users[from_user]['in_call'] = True
        active_users[from_user]['current_call'] = call_id
        
        success = await send_to_user(to_user, {
            'type': 'incoming_call',
            'from': from_user,
            'call_id': call_id,
            'timestamp': datetime.now().isoformat()
        })
        
        if not success:
            del active_calls[call_id]
            active_users[from_user]['in_call'] = False
            active_users[from_user]['current_call'] = None
            await websocket.send(json.dumps({
                'type': 'call_error',
                'message': 'Не удалось дозвониться',
                'call_id': call_id
            }))
    
    elif message_type == 'call_answer':
        to_user = data.get('to')
        call_id = data.get('call_id')
        answer = data.get('answer', 'accept')
        
        if call_id in active_calls:
            call = active_calls[call_id]
            caller = call['caller']
            callee = call['callee']
            
            if answer == 'accept':
                call['state'] = 'active'
                active_users[callee]['in_call'] = True
                active_users[callee]['current_call'] = call_id
                
                await send_to_user(caller, {
                    'type': 'call_accepted',
                    'from': callee,
                    'call_id': call_id,
                    'timestamp': datetime.now().isoformat()
                })
                
                await send_to_user(callee, {
                    'type': 'call_connected',
                    'to': caller,
                    'call_id': call_id
                })
            else:
                await send_to_user(caller, {
                    'type': 'call_rejected',
                    'from': callee,
                    'call_id': call_id
                })
                active_users[caller]['in_call'] = False
                active_users[caller]['current_call'] = None
                del active_calls[call_id]
        else:
            await websocket.send(json.dumps({
                'type': 'call_error',
                'message': 'Звонок не найден',
                'call_id': call_id
            }))
    
    elif message_type == 'call_end':
        call_id = data.get('call_id')
        
        if call_id in active_calls:
            call = active_calls[call_id]
            other_user = call['caller'] if call['callee'] == from_user else call['callee']
            
            await send_to_user(other_user, {
                'type': 'call_ended',
                'from': from_user,
                'call_id': call_id
            })
            
            for user in [call['caller'], call['callee']]:
                if user in active_users:
                    active_users[user]['in_call'] = False
                    active_users[user]['current_call'] = None
            
            del active_calls[call_id]
            
            await websocket.send(json.dumps({
                'type': 'call_end_confirmed',
                'call_id': call_id
            }))
    
    elif message_type == 'call_audio':
        to_user = data.get('to')
        call_id = data.get('call_id')
        audio_data = data.get('audio')
        
        if to_user and call_id and audio_data:
            if call_id in active_calls and active_calls[call_id]['state'] == 'active':
                if from_user in [active_calls[call_id]['caller'], active_calls[call_id]['callee']]:
                    await send_to_user(to_user, {
                        'type': 'call_audio',
                        'from': from_user,
                        'call_id': call_id,
                        'audio': audio_data
                    })
    
    # ===== ГРУППОВЫЕ ЗВОНКИ =====
    elif message_type == 'group_create':
        room = data.get('room')
        from_user = data.get('from')
        
        print(f"\n🎯 СОЗДАНИЕ КОМНАТЫ: {room} от {from_user}")
        
        group_rooms[room] = {
            'creator': from_user,
            'participants': [from_user]
        }
        
        # Рассылаем всем о новой комнате
        for username in active_users:
            if username != from_user:
                await send_to_user(username, {
                    'type': 'group_created',
                    'room': room,
                    'from': from_user
                })
    
    elif message_type == 'group_join':
        room = data.get('room')
        from_user = data.get('from')
        
        print(f"\n👤 ПРИСОЕДИНЕНИЕ: {from_user} к {room}")
        
        if room not in group_rooms:
            return
        
        if from_user not in group_rooms[room]['participants']:
            group_rooms[room]['participants'].append(from_user)
            
            # Уведомляем всех участников
            for p in group_rooms[room]['participants']:
                if p != from_user:
                    await send_to_user(p, {
                        'type': 'group_user_joined',
                        'room': room,
                        'from': from_user
                    })
    
    elif message_type == 'group_audio':
        room = data.get('room')
        from_user = data.get('from')
        audio = data.get('audio')
        
        if room in group_rooms:
            for p in group_rooms[room]['participants']:
                if p != from_user:
                    await send_to_user(p, {
                        'type': 'group_audio',
                        'room': room,
                        'from': from_user,
                        'audio': audio
                    })
    
    elif message_type == 'group_leave':
        room = data.get('room')
        from_user = data.get('from')
        
        if room in group_rooms and from_user in group_rooms[room]['participants']:
            group_rooms[room]['participants'].remove(from_user)
            
            for p in group_rooms[room]['participants']:
                await send_to_user(p, {
                    'type': 'group_user_left',
                    'room': room,
                    'from': from_user
                })
            
            if not group_rooms[room]['participants']:
                del group_rooms[room]
    
    elif message_type == 'group_end':
        room = data.get('room')
        from_user = data.get('from')
        
        if room in group_rooms and group_rooms[room]['creator'] == from_user:
            for p in group_rooms[room]['participants']:
                if p != from_user:
                    await send_to_user(p, {
                        'type': 'group_ended',
                        'room': room,
                        'from': from_user
                    })
            del group_rooms[room]
    
    elif message_type == 'get_group_rooms':
        from_user = data.get('from')
        
        for room, room_data in group_rooms.items():
            await send_to_user(from_user, {
                'type': 'group_created',
                'room': room,
                'from': room_data['creator']
            })

    # ===== ПЕРЕПОДКЛЮЧЕНИЕ ВО ВРЕМЯ ЗВОНКА =====
    elif message_type == 'call_reconnect':
        to_user = data.get('to')
        call_id = data.get('call_id')
        from_user = data.get('from')
        
        if to_user and call_id:
            print(f"🔄 Сигнал переподключения звонка {call_id} от {from_user} к {to_user}")
            await send_to_user(to_user, {
                'type': 'call_reconnect',
                'from': from_user,
                'call_id': call_id
            })

    elif message_type == 'group_reconnect':
        room = data.get('room')
        call_id = data.get('call_id')
        from_user = data.get('from')
        
        if room and call_id and room in group_rooms:
            print(f"🔄 Сигнал переподключения группы {room} от {from_user}")
            for p in group_rooms[room]['participants']:
                if p != from_user:
                    await send_to_user(p, {
                        'type': 'group_reconnect',
                        'room': room,
                        'call_id': call_id,
                        'from': from_user
                    })
    
    # ===== МЕДИА СООБЩЕНИЯ =====
    elif message_type == 'voice_message':
        to_user = data.get('to')
        audio_data = data.get('audio')
        duration = data.get('duration', 0)
        sample_rate = data.get('sample_rate', 44100)
        message_id = data.get('message_id')
        
        if to_user and audio_data and message_id:
            filename = f"voice_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
            filepath = f'server/uploads/voice/{filename}'
            
            try:
                with open(filepath, 'wb') as f:
                    f.write(base64.b64decode(audio_data))
            except Exception as e:
                print(f"Ошибка сохранения голоса: {e}")
            
            success = await send_to_user(to_user, {
                'type': 'voice_message',
                'from': from_user,
                'audio': audio_data,
                'duration': duration,
                'sample_rate': sample_rate,
                'message_id': message_id,
                'timestamp': datetime.now().isoformat()
            })
            
            if success:
                await websocket.send(json.dumps({
                    'type': 'message_sent',
                    'to': to_user,
                    'message_id': message_id
                }))
            else:
                await websocket.send(json.dumps({
                    'type': 'message_error',
                    'message_id': message_id,
                    'error': 'Пользователь не найден'
                }))
    
    elif message_type == 'image_message':
        to_user = data.get('to')
        image_data = data.get('image')
        filename = data.get('filename')
        file_size = data.get('file_size', 0)
        message_id = data.get('message_id')
        timestamp = data.get('timestamp')
        
        if to_user and image_data and message_id:
            success = await send_to_user(to_user, {
                'type': 'image_message',
                'from': from_user,
                'image': image_data,
                'filename': filename,
                'file_size': file_size,
                'message_id': message_id,
                'timestamp': timestamp
            })
            
            if success:
                await websocket.send(json.dumps({
                    'type': 'message_sent',
                    'to': to_user,
                    'message_id': message_id
                }))
    
    elif message_type == 'video_message':
        to_user = data.get('to')
        video_data = data.get('video')
        filename = data.get('filename')
        file_size = data.get('file_size', 0)
        message_id = data.get('message_id')
        timestamp = data.get('timestamp')
        
        if to_user and video_data and message_id:
            success = await send_to_user(to_user, {
                'type': 'video_message',
                'from': from_user,
                'video': video_data,
                'filename': filename,
                'file_size': file_size,
                'message_id': message_id,
                'timestamp': timestamp
            })
            
            if success:
                await websocket.send(json.dumps({
                    'type': 'message_sent',
                    'to': to_user,
                    'message_id': message_id
                }))
    
    # ===== ФАЙЛЫ =====
    elif message_type == 'file_info':
        to_user = data.get('to')
        filename = data.get('filename')
        file_size = data.get('file_size', 0)
        total_chunks = data.get('total_chunks')
        file_id = data.get('file_id')
        file_type = data.get('file_type', 'unknown')
        
        await send_to_user(to_user, {
            'type': 'file_info',
            'from': from_user,
            'filename': filename,
            'file_size': file_size,
            'total_chunks': total_chunks,
            'file_id': file_id,
            'file_type': file_type
        })
    
    elif message_type == 'file_chunk':
        to_user = data.get('to')
        file_id = data.get('file_id')
        chunk_index = data.get('chunk_index')
        chunk_data = data.get('data')
        is_last = data.get('is_last', False)
        
        await send_to_user(to_user, {
            'type': 'file_chunk',
            'from': from_user,
            'file_id': file_id,
            'chunk_index': chunk_index,
            'data': chunk_data,
            'is_last': is_last
        })

    # ===== АУДИОФАЙЛЫ =====
    elif message_type == 'audio_file_message':
        to_user = data.get('to')
        from_user = websocket_to_user.get(websocket)
        audio_data = data.get('audio_data')
        filename = data.get('filename')
        file_size = data.get('file_size', 0)
        message_id = data.get('message_id')
        timestamp = data.get('timestamp')
        
        print(f"\n🎵 ПОЛУЧЕН АУДИОФАЙЛ НА СЕРВЕРЕ:")
        print(f"   От: {from_user}")
        print(f"   Кому: {to_user}")
        print(f"   Файл: {filename}")
        print(f"   Размер: {file_size}")
        print(f"   ID: {message_id}")
        print(f"   Данные есть: {audio_data is not None}")
        
        if to_user and audio_data and message_id:
            # Отправляем получателю
            success = await send_to_user(to_user, {
                'type': 'audio_file_message',
                'from': from_user,
                'audio_data': audio_data,
                'filename': filename,
                'file_size': file_size,
                'message_id': message_id,
                'timestamp': timestamp
            })
            
            if success:
                print(f"   ✅ Аудиофайл отправлен {to_user}")
                await websocket.send(json.dumps({
                    'type': 'message_sent',
                    'to': to_user,
                    'message_id': message_id
                }))
            else:
                print(f"   ❌ Не удалось отправить аудиофайл {to_user}")
                await websocket.send(json.dumps({
                    'type': 'message_error',
                    'message_id': message_id,
                    'error': 'Пользователь не найден'
                }))
    
    # ===== ОЧИСТКА ЧАТА =====
    elif message_type == 'clear_chat':
        to_user = data.get('to')
        clear_id = data.get('clear_id')
        from_user = data.get('from')
        
        if to_user and clear_id and from_user:
            success = await send_to_user(to_user, {
                'type': 'clear_chat',
                'from': from_user,
                'clear_id': clear_id
            })
            
            if success:
                await websocket.send(json.dumps({
                    'type': 'clear_chat_sent',
                    'to': to_user,
                    'clear_id': clear_id
                }))

    # ===== РЕГИСТРАЦИЯ =====
    elif message_type == 'register':
        username = data.get('username')
        password = data.get('password')
        device_id = data.get('device_id')
        
        if not username or not password or not device_id:
            await websocket.send(json.dumps({
                'type': 'register_error',
                'message': 'Не все поля заполнены'
            }))
            return
        
        success, message = auth_manager.register(username, password, device_id)
        
        if success:
            await websocket.send(json.dumps({
                'type': 'register_success',
                'message': 'Регистрация успешна'
            }))
        else:
            await websocket.send(json.dumps({
                'type': 'register_error',
                'message': message
            }))
    
    # ===== ДОБАВЛЕНИЕ УСТРОЙСТВА =====
    elif message_type == 'add_device':
        username = data.get('username')
        password = data.get('password')
        device_id = data.get('device_id')
        
        if not username or not password or not device_id:
            await websocket.send(json.dumps({
                'type': 'add_device_error',
                'message': 'Не все поля заполнены'
            }))
            return
        
        success, message = auth_manager.add_device(username, password, device_id)
        
        if success:
            await websocket.send(json.dumps({
                'type': 'add_device_success',
                'message': message
            }))
        else:
            await websocket.send(json.dumps({
                'type': 'add_device_error',
                'message': message
            }))

async def handler(websocket):
    """Основной обработчик подключений"""
    client_ip = websocket.remote_address[0]
    client_port = websocket.remote_address[1]
    print(f"\n🔌 Новое подключение от {client_ip}:{client_port}")
    
    try:
        # Логин и аутентификация
        async for message in websocket:
            try:
                data = json.loads(message)
                
                if data.get('type') == 'login':
                    username = data.get('username')
                    password = data.get('password')
                    device_id = data.get('device_id')
                    session_token = data.get('session_token')
                    
                    if not username:
                        await websocket.send(json.dumps({
                            'type': 'login_error',
                            'message': 'Имя пользователя обязательно'
                        }))
                        continue
                    
                    # Если есть токен сессии, проверяем его
                    if session_token:
                        session_user = auth_manager.validate_session(session_token)
                        if session_user == username:
                            # Сессия действительна, пропускаем без проверки пароля
                            print(f"✅ Вход по сессии для {username}")
                            
                            # Проверяем, не в сети ли уже этот пользователь
                            if username in active_users:
                                print(f"⚠️ Пользователь {username} уже в сети, завершаем старое соединение")
                                old_ws = active_users[username]['websocket']
                                try:
                                    await old_ws.send(json.dumps({
                                        'type': 'force_disconnect',
                                        'message': 'Вы вошли с другого устройства'
                                    }))
                                    await old_ws.close()
                                except:
                                    pass
                                await unregister(old_ws)
                            
                            # Регистрируем пользователя
                            success = await register(websocket, username)
                            
                            if success:
                                await websocket.send(json.dumps({
                                    'type': 'login_success',
                                    'username': username,
                                    'session_token': session_token
                                }))
                                
                                users_list = list(active_users.keys())
                                await websocket.send(json.dumps({
                                    'type': 'users_list',
                                    'users': users_list
                                }))
                                
                                await broadcast({
                                    'type': 'user_joined',
                                    'username': username
                                }, exclude=websocket)
                                
                                print(f"📢 {username} вошел в чат")
                                break
                            else:
                                continue
                        else:
                            await websocket.send(json.dumps({
                                'type': 'login_error',
                                'message': 'Недействительная сессия'
                            }))
                            continue
                    
                    # Если нет сессии, обязательно требуем пароль и устройство
                    elif not password or not device_id:
                        await websocket.send(json.dumps({
                            'type': 'login_error',
                            'message': 'Требуется пароль и идентификатор устройства'
                        }))
                        continue
                    
                    # Пытаемся выполнить вход через AuthManager
                    else:
                        print(f"🔐 Попытка входа для {username} с устройством {device_id[:20]}...")
                        success, message, new_session = auth_manager.login(username, password, device_id)
                        
                        if not success:
                            print(f"❌ Ошибка входа для {username}: {message}")
                            await websocket.send(json.dumps({
                                'type': 'login_error',
                                'message': message
                            }))
                            continue
                    
                    # Проверяем, не в сети ли уже этот пользователь
                    if username in active_users:
                        print(f"⚠️ Пользователь {username} уже в сети, завершаем старое соединение")
                        old_ws = active_users[username]['websocket']
                        try:
                            await old_ws.send(json.dumps({
                                'type': 'force_disconnect',
                                'message': 'Вы вошли с другого устройства'
                            }))
                            await old_ws.close()
                        except:
                            pass
                        await unregister(old_ws)
                    
                    # Регистрируем нового пользователя
                    success = await register(websocket, username)
                    
                    if success:
                        await websocket.send(json.dumps({
                            'type': 'login_success',
                            'username': username,
                            'session_token': new_session
                        }))
                        
                        users_list = list(active_users.keys())
                        await websocket.send(json.dumps({
                            'type': 'users_list',
                            'users': users_list
                        }))
                        
                        await broadcast({
                            'type': 'user_joined',
                            'username': username
                        }, exclude=websocket)
                        
                        print(f"📢 {username} вошел в чат")
                        break
                
                elif data.get('type') == 'register':
                    username = data.get('username')
                    password = data.get('password')
                    device_id = data.get('device_id')
                    
                    if not username or not password or not device_id:
                        await websocket.send(json.dumps({
                            'type': 'register_error',
                            'message': 'Не все поля заполнены'
                        }))
                        continue
                    
                    success, message = auth_manager.register(username, password, device_id)
                    
                    if success:
                        await websocket.send(json.dumps({
                            'type': 'register_success',
                            'message': 'Регистрация успешна'
                        }))
                        print(f"✅ Новый пользователь зарегистрирован: {username}")
                    else:
                        await websocket.send(json.dumps({
                            'type': 'register_error',
                            'message': message
                        }))
                    continue
                
                elif data.get('type') == 'add_device':
                    username = data.get('username')
                    password = data.get('password')
                    device_id = data.get('device_id')
                    
                    if not username or not password or not device_id:
                        await websocket.send(json.dumps({
                            'type': 'add_device_error',
                            'message': 'Не все поля заполнены'
                        }))
                        continue
                    
                    success, message = auth_manager.add_device(username, password, device_id)
                    
                    if success:
                        await websocket.send(json.dumps({
                            'type': 'add_device_success',
                            'message': message
                        }))
                        print(f"📱 Добавлено новое устройство для {username}")
                    else:
                        await websocket.send(json.dumps({
                            'type': 'add_device_error',
                            'message': message
                        }))
                    continue
                
                else:
                    await websocket.send(json.dumps({
                        'type': 'error',
                        'message': 'Ожидается логин, регистрация или добавление устройства'
                    }))
                    
            except json.JSONDecodeError:
                await websocket.send(json.dumps({
                    'type': 'error',
                    'message': 'Неверный формат сообщения'
                }))
        
        # Основной цикл обработки сообщений после успешного входа
        async for message in websocket:
            try:
                data = json.loads(message)
                await handle_message(websocket, data)
            except json.JSONDecodeError:
                pass
                
    except websockets.exceptions.ConnectionClosed:
        print(f"🔌 Соединение закрыто для {client_ip}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
    finally:
        await unregister(websocket)

async def force_disconnect_user(username, message="Вы были отключены"):
    """Принудительно отключить пользователя"""
    if username in active_users:
        try:
            await active_users[username]['websocket'].send(json.dumps({
                'type': 'force_disconnect',
                'message': message
            }))
            await active_users[username]['websocket'].close()
        except:
            pass
        await unregister(active_users[username]['websocket'])

async def main():
    """Запуск сервера с выбором порта"""
    # Получаем порт из аргументов командной строки
    requested_port = parse_arguments()
    
    print("=" * 60)
    print("🚀 СЕРВЕР МЕССЕНДЖЕРА")
    print("=" * 60)
    
    # Проверяем, свободен ли запрошенный порт
    if not check_port(requested_port):
        print(f"\n⚠️ Порт {requested_port} занят!")
        
        # Ищем свободный порт
        free_port = find_free_port(requested_port + 1)
        if free_port:
            print(f"✅ Найден свободный порт: {free_port}")
            port = free_port
        else:
            print("❌ Нет свободных портов!")
            return
    else:
        port = requested_port
        print(f"✅ Порт {port} свободен")
    
    ips = get_all_ips()
    
    print(f"\n📡 Сервер запускается на порту: {port}")
    print("\n📡 Адреса для подключения:")
    print("-" * 40)
    for name, ip in ips:
        print(f"   {name}: ws://{ip}:{port}")
    print("-" * 40)
    
    # Показываем команду для запуска клиента
    print(f"\n👉 Для подключения клиента введите IP: {get_local_ip()}")
    print(f"👉 Порт: {port}")
    print("=" * 60)
    
    try:
        # Запускаем сервер
        server = await websockets.serve(
            handler,
            "0.0.0.0",
            port,
            max_size=500_000_000,
            ping_interval=60,        # Пинг каждые 60 секунд
            ping_timeout=120,          # Ждём ответ 120 секунд
            close_timeout=30
        )
        
        # Запускаем проверку соединений
        asyncio.create_task(check_connections())
        
        print("\n✅ СЕРВЕР ГОТОВ К РАБОТЕ!")
        print("Нажмите Ctrl+C для остановки")
        print("=" * 60)
        
        await asyncio.Future()
        
    except OSError as e:
        print(f"\n❌ Ошибка запуска: {e}")
        if e.errno == 10048:
            print("   Порт уже используется!")
            print("   Попробуйте другой порт:")
            print(f"   python server.py {port + 1}")
    except Exception as e:
        print(f"\n❌ Ошибка запуска: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Сервер остановлен")
