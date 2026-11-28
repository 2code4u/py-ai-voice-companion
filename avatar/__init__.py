"""
Avatar module — абстракции и реализации аватара.

Импорты:
  from avatar.base_avatar import BaseAvatar   # Абстрактный базовый класс
  from avatar.vtube_avatar import VTubeAvatar  # Реализация через VTube Studio
"""

from avatar.base_avatar import BaseAvatar

__all__ = ["BaseAvatar", "VTubeAvatar"]
