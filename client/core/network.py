import asyncio
import websockets
import json
import socket
import threading
import time

class NetworkManager:
    """Управление сетевыми соединениями"""
    
    def __init__(self, server_ip, server_port=8765):
        self.server_ip = server_ip
        self.server_port = server_port
        self.websocket = None
        self.connected = False
        self.message_handler = None
        self.group_handler = None
        self.username = None
        self.loop = None
        self.thread = None
        self.running = False
        self.callback = None
        self.reconnect_attempts = 0
        self.max_reconnect = 3
        self.should_reconnect = True
        self.manual_disconnect = False
        self.in_call = False
        self._reconnect_lock = threading.Lock()
        self._is_reconnecting = False
        
        # Система пингов
        self.last_ping_time = time.time()
        self.last_pong_time = time.time()
        self.ping_interval = 20
        self.ping_task = None
        self.monitor_task = None
    
    def set_message_handler(self, handler):
        """Установка обработчика обычных сообщений"""
        self.message_handler = handler
    
    def set_group_handler(self, handler):
        """Установка обработчика групповых сообщений"""
        self.group_handler = handler
    
    def set_in_call(self, in_call):
        """Установка статуса звонка"""
        self.in_call = in_call
        if in_call:
            print("📞 NetworkManager: режим звонка активирован")
        else:
            print("📞 NetworkManager: режим звонка деактивирован")
    
    def start(self, username, callback, password=None, device_id=None, session_token=None):
        """Запуск подключения с аутентификацией"""
        self.username = username
        self.password = password
        self.device_id = device_id
        self.session_token = session_token
        self.callback = callback
        self.running = True
        self.should_reconnect = True
        self.reconnect_attempts = 0
        self._is_reconnecting = False
        
        self.thread = threading.Thread(target=self._run_event_loop, daemon=True)
        self.thread.start()
    
    def _run_event_loop(self):
        """Запуск цикла событий"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        
        try:
            self.loop.run_until_complete(self._connect())
        except Exception as e:
            print(f"Ошибка в цикле событий: {e}")
        finally:
            self.loop.close()
    
    async def _connect(self):
        """Подключение к серверу с аутентификацией"""
        try:
            url = f"ws://{self.server_ip}:{self.server_port}"
            print(f"🔌 Подключение к {url}...")
            
            self.websocket = await asyncio.wait_for(
                websockets.connect(
                    url,
                    max_size=100_000_000,
                    ping_interval=20,
                    ping_timeout=10
                ),
                timeout=10
            )
            
            print(f"✅ Подключено к {url}")
            
            # Формируем данные для аутентификации
            auth_data = {
                'type': 'login',
                'username': self.username
            }
            
            # Добавляем данные аутентификации, если есть
            if hasattr(self, 'password') and self.password:
                auth_data['password'] = self.password
            if hasattr(self, 'device_id') and self.device_id:
                auth_data['device_id'] = self.device_id
            if hasattr(self, 'session_token') and self.session_token:
                auth_data['session_token'] = self.session_token
            
            # Отправляем логин с аутентификацией
            await self.websocket.send(json.dumps(auth_data))
            
            # Ждем ответ
            response = await asyncio.wait_for(self.websocket.recv(), timeout=10)
            data = json.loads(response)
            
            if data.get('type') == 'login_error':
                error_msg = data.get('message', 'Ошибка входа')
                print(f"❌ Ошибка входа: {error_msg}")
                
                if "уже на сервере" in error_msg:
                    print("⚠️ Этот пользователь уже в сети")
                elif "неверный пароль" in error_msg.lower():
                    print("⚠️ Неверный пароль")
                elif "устройство" in error_msg.lower():
                    print("⚠️ Проблема с устройством")
                
                if self.callback:
                    self.callback(False, [], error_msg)
                return
            
            if data.get('type') == 'login_success':
                self.connected = True
                self.reconnect_attempts = 0
                self._is_reconnecting = False
                self.last_ping_time = time.time()
                self.last_pong_time = time.time()
                
                # Сохраняем токен сессии, если есть
                if 'session_token' in data:
                    self.session_token = data['session_token']
                
                # Запускаем задачи мониторинга
                self.ping_task = asyncio.create_task(self._ping_sender())
                self.monitor_task = asyncio.create_task(self._connection_monitor())
                
                # Получаем список пользователей
                response = await asyncio.wait_for(self.websocket.recv(), timeout=10)
                data = json.loads(response)
                users = []
                if data.get('type') == 'users_list':
                    users = [u for u in data.get('users', []) if u != self.username]
                
                if self.callback:
                    self.callback(True, users, None)
                
                # Запускаем прослушивание
                await self._listen()
            
        except asyncio.TimeoutError:
            print("⏱️ Таймаут подключения")
            self._schedule_reconnect()
        except Exception as e:
            print(f"❌ Ошибка подключения: {e}")
            self._schedule_reconnect()
    
    async def _ping_sender(self):
        """Отправка пингов"""
        while self.connected and self.running:
            await asyncio.sleep(self.ping_interval)
            if self.connected and self.websocket:
                try:
                    await self.websocket.send(json.dumps({'type': 'ping'}))
                    self.last_ping_time = time.time()
                except:
                    pass
    
    async def _connection_monitor(self):
        """Мониторинг соединения"""
        while self.connected and self.running:
            await asyncio.sleep(5)
            
            if not self.connected:
                break
                
            time_since_pong = time.time() - self.last_pong_time
            if time_since_pong > 45:
                print(f"⚠️ Нет ответа на пинги {time_since_pong:.1f}с")
                self.connected = False
                self._schedule_reconnect()
                break
    
    async def _listen(self):
        """Прослушивание входящих сообщений"""
        try:
            while self.running and self.connected:
                try:
                    message = await asyncio.wait_for(self.websocket.recv(), timeout=5.0)
                    self.last_pong_time = time.time()
                    
                    data = json.loads(message)
                    msg_type = data.get('type')
                    
                    if msg_type == 'ping':
                        await self.websocket.send(json.dumps({'type': 'pong'}))
                        continue
                    
                    if msg_type == 'pong':
                        continue
                    
                    if msg_type and msg_type.startswith('group_') and self.group_handler:
                        self.group_handler(data)
                    elif self.message_handler:
                        await self._handle_message(data)
                        
                except asyncio.TimeoutError:
                    continue
                except websockets.exceptions.ConnectionClosed:
                    print("🔌 Соединение закрыто")
                    self.connected = False
                    self._schedule_reconnect()
                    break
                except Exception as e:
                    print(f"❌ Ошибка при получении: {e}")
                    self.connected = False
                    self._schedule_reconnect()
                    break
                    
        except Exception as e:
            print(f"❌ Ошибка в _listen: {e}")
        finally:
            self.connected = False
    
    async def _handle_message(self, data):
        """Обработка сообщения"""
        if self.message_handler:
            await self.message_handler(data)
    
    def _schedule_reconnect(self):
        """Планирование переподключения"""
        if not self.should_reconnect or self._is_reconnecting or self.manual_disconnect:
            return
        
        with self._reconnect_lock:
            if self._is_reconnecting:
                return
            self._is_reconnecting = True
        
        self.reconnect_attempts += 1
        if self.reconnect_attempts > self.max_reconnect:
            print("❌ Превышено максимальное количество попыток переподключения")
            if self.callback:
                self.callback(False, [], "Не удалось подключиться")
            self._is_reconnecting = False
            return
        
        delay = min(30, 2 ** self.reconnect_attempts)
        print(f"⏳ Планирование переподключения через {delay}с (попытка {self.reconnect_attempts})")
        
        if self.loop:
            asyncio.run_coroutine_threadsafe(
                self._delayed_reconnect(delay),
                self.loop
            )
    
    async def _delayed_reconnect(self, delay):
        """Задержка перед переподключением"""
        print(f"⏳ Ожидание {delay}с перед переподключением...")
        await asyncio.sleep(delay)
        await self._connect()
    
    def send(self, data):
        """Отправка данных с проверкой соединения"""
        if self.connected and self.websocket and self.loop:
            # Проверяем размер данных
            data_size = len(json.dumps(data))
            if data_size > 10_000_000:  # > 10 МБ
                print(f"⚠️ Отправка больших данных ({data_size/1024/1024:.1f} МБ)")
            
            asyncio.run_coroutine_threadsafe(
                self._send_data(data),
                self.loop
            )
            return True
        else:
            print(f"⚠️ Нет соединения, сообщение не отправлено")
            return False
    
    async def _send_data(self, data):
        """Отправка данных (внутренний метод)"""
        try:
            await self.websocket.send(json.dumps(data))
        except websockets.exceptions.ConnectionClosed:
            print("🔌 Соединение закрыто при отправке")
            self.connected = False
            self._schedule_reconnect()
        except Exception as e:
            print(f"❌ Ошибка отправки: {e}")
    
    def reconnect(self, username, callback):
        """Ручное переподключение"""
        print("🔄 Ручное переподключение...")
        
        with self._reconnect_lock:
            if self._is_reconnecting:
                print("⚠️ Уже выполняется переподключение")
                return
            self._is_reconnecting = True
        
        self.username = username
        self.callback = callback
        self.manual_disconnect = False
        self.should_reconnect = True
        self.reconnect_attempts = 0
        self.connected = False
        self.running = True
        
        # Закрываем старое соединение
        if self.websocket and self.loop:
            future = asyncio.run_coroutine_threadsafe(
                self._force_close(),
                self.loop
            )
            try:
                future.result(timeout=3)
                print("✅ Старое соединение закрыто")
            except Exception as e:
                print(f"⚠️ Ошибка при закрытии: {e}")
        
        # Даем время на закрытие
        time.sleep(1)
        
        # Перезапускаем поток, если нужно
        if not self.thread or not self.thread.is_alive():
            print("🔄 Перезапуск потока...")
            self.thread = threading.Thread(target=self._run_event_loop, daemon=True)
            self.thread.start()
        else:
            print("🔄 Инициирование переподключения через существующий поток...")
            if self.loop:
                asyncio.run_coroutine_threadsafe(
                    self._connect(),
                    self.loop
                )
    
    async def _force_close(self):
        """Принудительное закрытие соединения"""
        try:
            if self.websocket:
                # Отправляем закрывающий фрейм
                await self.websocket.close()
                self.websocket = None
                print("✅ Соединение закрыто")
        except Exception as e:
            print(f"⚠️ Ошибка при закрытии: {e}")
            self.websocket = None
    
    def stop(self):
        """Остановка соединения"""
        print("🛑 Остановка соединения...")
        self.should_reconnect = False
        self.running = False
        self.connected = False
        self.manual_disconnect = True
        
        if self.websocket and self.loop:
            future = asyncio.run_coroutine_threadsafe(
                self._force_close(),
                self.loop
            )
            try:
                future.result(timeout=3)
            except:
                pass
