"""Модели сообщений для передачи между процессами через multiprocessing.Queue."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MessageType(str, Enum):
    """Типы сообщений, передаваемых через Queue."""
    RAW_AUDIO = "raw_audio_bin"      # Бинарные данные аудио
    STT_TEXT = "stt_text"            # Транскрибированный текст
    ANALYSIS = "analysis"            # Результат анализа для LLM
    STATUS = "status"                # Статус процесса
    SPEECH_STARTED = "speech_start"  # Сигнал начала речи (для прерывания TTS)


@dataclass(slots=True)
class AudioMessage:
    """Сообщение для передачи между процессами."""
    type: MessageType
    data: bytes | str = b""
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Быстрая сериализация в словарь для логирования без копирования bytes."""
        return {
            "type": self.type.value,
            "data": f"<bytes:{len(self.data)}>" if isinstance(self.data, bytes) else self.data,
            "timestamp": self.timestamp,
            "metadata": self.metadata.copy(),
        }

    def __repr__(self) -> str:
        return (
            f"AudioMessage(type={self.type.value}, "
            f"data_len={len(self.data)}, "
            f"ts={self.timestamp:.3f})"
        )
