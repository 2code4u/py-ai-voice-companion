"""
Абстрактный базовый класс для TTS-модуля.

Позволяет заменить ядро (Gradio+RVC → edge-tts → Piper → Azure → любой другой).
Все реализации должны наследоваться от BaseTTS.
"""

from abc import ABC, abstractmethod


class BaseTTS(ABC):
    """Базовый класс для TTS-модулей."""

    @abstractmethod
    def synthesize(self, text: str) -> str:
        """
        Генерирует аудио из текста.

        Args:
            text: Текст для озвучки

        Returns:
            Путь к сохранённому аудиофайлу или bytes с аудио
        """
        ...

    @abstractmethod
    def play_audio(self, audio_data: str | bytes):
        """
        Воспроизводит аудио через виртуальный микрофон.

        Args:
            audio_data: Путь к файлу или bytes с аудио
        """
        ...

    def speak(self, text: str, toMe: bool = False):
        """
        Полный цикл: синтез + воспроизведение.
        Базовая реализация, можно переопределить в подклассах.
        """
        audio_data = self.synthesize(text)
        self.play_audio(audio_data, toMe)
        return audio_data
