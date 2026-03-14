import threading
import winsound
import os

class NotificationSound:
    """Воспроизведение звуков уведомлений"""
    
    @staticmethod
    def play_sound(sound_type="message"):
        """Воспроизвести звук в отдельном потоке"""
        def play():
            try:
                if sound_type == "message":
                    # Частота 800Hz, длительность 200ms
                    winsound.Beep(300, 200)
                elif sound_type == "call":
                    winsound.Beep(500, 500)
                elif sound_type == "online":
                    winsound.Beep(400, 100)
            except:
                pass
        
        threading.Thread(target=play, daemon=True).start()
