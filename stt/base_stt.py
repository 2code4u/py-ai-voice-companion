"""
Абстрактный базовый класс для STT-модуля.

Позволяет заменить ядро (Whisper API → Whisper local → Vosk → AnySpeech → любой другой).
Все реализации должны наследоваться от BaseSTT.
"""

from abc import ABC, abstractmethod


class BaseSTT(ABC):
    """Базовый класс для STT-модулей."""

    @abstractmethod
    def recognize(self, audio_data: bytes) -> str:
        """
        Распознаёт текст из аудиоданных.

        Args:
            audio_data: WAV/PCM данные в bytes

        Returns:
            Распознанный текст
        """
        ...

    @abstractmethod
    def listen_once(self, duration: float = 3.0) -> str:
        """
        Полный цикл: запись + распознавание.
        """
        audio = self.record_audio(duration)
        return self.recognize(audio)
