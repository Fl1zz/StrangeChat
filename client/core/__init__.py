"""
Core modules for Strange Chat Client
"""

from client.core.messenger_client import MessengerClient
from client.core.network import NetworkManager
from client.core.audio_manager import AudioManager
from client.core.user_auth import UserAuth
from client.core.settings_manager import SettingsManager

__all__ = [
    'MessengerClient',
    'NetworkManager',
    'AudioManager',
    'UserAuth',
    'SettingsManager'
]
