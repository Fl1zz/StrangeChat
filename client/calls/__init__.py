# Экспортируем все классы звонков
from .call_window import CallWindow
from .perfect_call import PerfectCallWindow
from .professional_call import ProfessionalCallWindow
# from .high_quality_call import HighQualityCallWindow  # Не используем

__all__ = [
    'CallWindow',
    'PerfectCallWindow',
    'ProfessionalCallWindow',
]
