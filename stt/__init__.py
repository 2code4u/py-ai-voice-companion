"""
STT module — абстракции и реализации Speech-to-Text.

Импорты:
  from stt.base_stt import BaseSTT           # Абстрактный базовый класс
  from stt.whisper_stt import CoreSTT     # Реализация через OpenAI Whisper
"""

from stt.base_stt import BaseSTT

__all__ = ["BaseSTT", "CoreSTT"]
