"""
TTS module — абстракции и реализации Text-to-Speech.

Импорты:
  from tts.base_tts import BaseTTS           # Абстрактный базовый класс
  from tts.gradio_tts import GradioTTS       # Реализация через Gradio+RVC
"""

from tts.base_tts import BaseTTS

__all__ = ["BaseTTS", "GradioTTS"]
