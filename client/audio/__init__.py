from .opus_processor import OpusProcessor, AudioJitterBuffer

# Явно указываем, что Opus не доступен (оставляем на всякий случай)
OPUS_AVAILABLE = False

__all__ = [
    'OpusProcessor',
    'AudioJitterBuffer',
    'OPUS_AVAILABLE'
]
