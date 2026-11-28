"""
Абстрактный базовый класс для Avatar-модуля.

Позволяет заменить ядро (VTube Studio → VSeeFace → Live2D → Unity → любой другой).
Все реализации должны наследоваться от BaseAvatar.
"""

from abc import ABC, abstractmethod


class BaseAvatar(ABC):
    """Базовый класс для Avatar-модулей."""

    def __init__(self):
        self._connected: bool = False

    @abstractmethod
    def connect(self) -> bool:
        """
        Подключается к движку аватара.

        Returns:
            True если подключение успешно
        """
        ...

    @property
    def is_connected(self) -> bool:
        """Проверяет, подключён ли аватар."""
        return self._connected

    @abstractmethod
    def set_emotion(self, emotion: str):
        """
        Устанавливает эмоцию аватара.

        Args:
            emotion: Название эмоции (зависит от движка)
        """
        ...

    @abstractmethod
    def set_mouth_open(self, value: float, transition_ms: int = 100):
        """
        Устанавливает открытие рта для липсинка.

        Args:
            value: Значение от 0.0 (закрыт) до 1.0 (открыт)
            transition_ms: Длительность перехода в мс
        """
        ...

    def trigger_animation(self, animation_id: str):
        """
        Запускает анимацию по ID.
        Базовая реализация (можно переопределить).
        """
        pass
