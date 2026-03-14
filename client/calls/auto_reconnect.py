"""
Модуль автоматического переподключения при звонках
Работает как надстройка над существующим кодом
"""

import threading
import time
import queue
from collections import deque
import numpy as np
import logging

import threading
import time

class CallReconnectManager:
    """Менеджер автоматического переподключения для звонков"""
    
    def __init__(self, call_window, network_manager=None, check_interval=5):  # network_manager теперь необязательный
        self.call_window = call_window
        self.network_manager = network_manager
        self.check_interval = check_interval
        self.monitoring_active = False
        self.monitor_thread = None
        
    def start_monitoring(self):
        """Запустить мониторинг соединения"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitor_thread = threading.Thread(target=self._monitor, daemon=True)
        self.monitor_thread.start()
        print("📊 Мониторинг соединения запущен")
    
    def _monitor(self):
        """Мониторинг состояния соединения"""
        while self.monitoring_active:
            try:
                # Проверяем, активен ли ещё звонок
                call_active = False
                if hasattr(self.call_window, 'call_active'):
                    call_active = self.call_window.call_active
                elif hasattr(self.call_window, 'is_closing'):
                    call_active = not self.call_window.is_closing
                else:
                    call_active = True
                
                if not call_active:
                    print("📴 Звонок завершен, останавливаем мониторинг")
                    break
                
                # Проверяем состояние сети, если есть network_manager
                if self.network_manager and hasattr(self.network_manager, 'connected'):
                    if not self.network_manager.connected:
                        print("⚠️ Соединение потеряно, пытаемся восстановить...")
                        self._handle_disconnection()
                
            except Exception as e:
                print(f"❌ Ошибка в мониторинге: {e}")
            
            time.sleep(self.check_interval)
    
    def _handle_disconnection(self):
        """Обработка потери соединения"""
        print("🔄 Попытка восстановления соединения...")
        if self.network_manager and hasattr(self.network_manager, 'reconnect'):
            self.network_manager.reconnect(self.network_manager.username, None)
    
    def stop_monitoring(self):
        """Остановить мониторинг"""
        self.monitoring_active = False
        print("📊 Мониторинг соединения остановлен")
    
    def packet_received(self):
        """Вызывается при получении любого пакета"""
        self.last_packet_time = time.time()
        self.quality_history.append(100)  # отличное качество
        
        # Если было переподключение - сбрасываем флаги
        if self.reconnect_in_progress:
            self.reconnect_in_progress = False
            self.reconnect_attempts = 0
            if self.on_reconnect_success:
                self.on_reconnect_success()
            print("✅ Соединение восстановлено")
    
    def packet_sent(self, audio_data=None):
        """Вызывается при отправке пакета"""
        # Сохраняем в буфер если нужно
        if self.buffer_enabled and audio_data:
            self.audio_buffer.append({
                'time': time.time(),
                'data': audio_data
            })
    
    def check_connection(self):
        """Проверка состояния соединения"""
        # Если уже идет переподключение - не проверяем
        if self.reconnect_in_progress:
            return
        
        # Проверяем время последнего пакета
        time_since_last = time.time() - self.last_packet_time
        
        # Если долго нет пакетов - качество падает
        if time_since_last > 0.5:
            quality = max(0, 100 - (time_since_last - 0.5) * 200)
            self.quality_history.append(quality)
        else:
            self.quality_history.append(100)
        
        # Вычисляем среднее качество
        if len(self.quality_history) >= 5:
            avg_quality = sum(self.quality_history) / len(self.quality_history)
            
            # Если качество упало ниже порога - начинаем переподключение
            if avg_quality < 30 and not self.reconnect_in_progress:
                self.initiate_reconnect()
    
    def initiate_reconnect(self):
        """Начать процесс переподключения"""
        if self.reconnect_in_progress:
            return
        
        self.reconnect_attempts += 1
        print(f"🔄 Попытка переподключения #{self.reconnect_attempts}")
        
        if self.reconnect_attempts > self.max_reconnect_attempts:
            print("❌ Слишком много попыток, останавливаем звонок")
            self.call_window.end_call()
            return
        
        self.reconnect_in_progress = True
        
        # Пытаемся переподключиться в отдельном потоке
        threading.Thread(target=self._do_reconnect, daemon=True).start()
    
    def _do_reconnect(self):
        """Процесс переподключения"""
        try:
            # Проверяем текущее соединение
            if self.network and not self.network.connected:
                print("🔄 Переподключение к серверу...")
                self.network.reconnect(self.username, self._on_reconnect_result)
            else:
                # Если соединение есть, возможно проблема в звонке
                self._restore_call()
                
        except Exception as e:
            print(f"❌ Ошибка при переподключении: {e}")
            self.reconnect_in_progress = False
            time.sleep(self.reconnect_cooldown)
            self.initiate_reconnect()
    
    def _on_reconnect_result(self, success, users, error_message=None):
        """Обработка результата переподключения к серверу"""
        if success:
            print("✅ Переподключение к серверу успешно")
            self._restore_call()
        else:
            print(f"❌ Ошибка переподключения к серверу: {error_message}")
            self.reconnect_in_progress = False
            time.sleep(self.reconnect_cooldown)
            self.initiate_reconnect()
    
    def _restore_call(self):
        """Восстановление звонка после переподключения"""
        print("🔄 Восстановление звонка...")
        
        # Для обычного звонка
        if not self.is_group_call:
            # Отправляем сигнал о восстановлении
            self.network.send({
                'type': 'call_reconnect',
                'to': self.call_window.username,
                'call_id': self.call_id,
                'from': self.username
            })
            
            # Отправляем буфер последних пакетов
            self._send_buffered_audio()
        
        # Для группового звонка
        else:
            self.network.send({
                'type': 'group_reconnect',
                'room': self.room_name,
                'call_id': self.call_id,
                'from': self.username
            })
            
            # Отправляем буфер для группы
            self._send_buffered_audio(is_group=True)
        
        # Сбрасываем счетчик попыток
        self.reconnect_attempts = 0
        
        # Ждем подтверждения
        time.sleep(1)
        
        # Если получили пакеты - соединение восстановлено
        if time.time() - self.last_packet_time < 2.0:
            self.reconnect_in_progress = False
            print("✅ Звонок восстановлен")
        else:
            # Если нет - пробуем снова
            self.reconnect_in_progress = False
            self.initiate_reconnect()
    
    def _send_buffered_audio(self, is_group=False):
        """Отправка буферизированного аудио для восстановления"""
        if not self.audio_buffer:
            return
        
        print(f"📦 Отправка {len(self.audio_buffer)} буферизированных пакетов")
        
        for item in self.audio_buffer:
            try:
                if is_group:
                    self.network.send({
                        'type': 'group_audio',
                        'room': self.room_name,
                        'audio': item['data'],
                        'from': self.username
                    })
                else:
                    self.network.send({
                        'type': 'call_audio',
                        'to': self.call_window.username,
                        'call_id': self.call_id,
                        'audio': item['data']
                    })
                time.sleep(0.01)  # небольшая задержка между пакетами
            except:
                pass
    
    def inject_into_call(self):
        """
        Внедрение менеджера в существующий звонок
        Это основной метод для интеграции
        """
        # Сохраняем оригинальные методы
        original_receive = self.call_window.receive_audio
        original_send = None
        
        # Перехватываем on_audio_send если есть
        if hasattr(self.call_window, 'on_audio_send'):
            original_send = self.call_window.on_audio_send
            
            def wrapped_send(audio_data):
                self.packet_sent(audio_data)
                if original_send:
                    original_send(audio_data)
            
            self.call_window.on_audio_send = wrapped_send
        
        # Оборачиваем receive_audio
        def wrapped_receive(audio_data):
            self.packet_received()
            original_receive(audio_data)
        
        self.call_window.receive_audio = wrapped_receive
        
        # Добавляем ссылку на менеджер в окно звонка
        self.call_window.reconnect_manager = self
        
        # Запускаем мониторинг
        self.start_monitoring()
        
        print("🔧 CallReconnectManager внедрен в звонок")
        return self


# ===== ФУНКЦИЯ ДЛЯ ЛЕГКОГО ПОДКЛЮЧЕНИЯ =====

def enable_auto_reconnect(call_window, network, username, call_id):
    """
    Включить автоматическое переподключение для звонка
    
    Args:
        call_window: объект окна звонка
        network: объект NetworkManager
        username: имя пользователя
        call_id: ID звонка
    
    Returns:
        CallReconnectManager: созданный менеджер
    """
    manager = CallReconnectManager(
        call_window=call_window,
        network=network,
        username=username,
        call_id=call_id,
        on_reconnect_success=lambda: print("✅ Звонок восстановлен после переподключения")
    )
    
    return manager.inject_into_call()
