"""Транскрипция аудио через Whisper (faster-whisper)."""

from __future__ import annotations

import gc
import os
from dataclasses import dataclass, field

import numpy as np
from faster_whisper import WhisperModel


@dataclass(slots=True)
class TranscriptionResult:
    """Результат транскрипции."""
    text: str
    confidence: float = 0.0
    duration: float = 0.0
    language: str = "unknown"
    segments: list[dict] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.text or not self.text.strip()


class WhisperWorker:
    """Работает с моделью Whisper для транскрипции аудио."""

    def __init__(
        self,
        model_size: str = "large-v3-turbo",
        device: str = "cuda",
        compute_type: str = "int8_float16",
        download_root: str | None = None,
        initial_prompt: str | None = None,
    ):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.download_root = download_root or os.getenv("MODEL_DOWNLOAD_ROOT")
        self.initial_prompt = initial_prompt

        self._model: WhisperModel | None = None
        self._initialized = False

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    def initialize(self) -> None:
        """Загрузить модель Whisper один раз при старте процесса."""
        if self._initialized:
            return

        print(f"Загрузка модели {self.model_size}...")
        self._model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
            download_root=self.download_root,
            cpu_threads=4,  # Для GPU не нужно плодить десятки потоков CPU
        )

        self._initialized = True
        print("Модель Whisper успешно загружена!")

    def transcribe(
        self,
        audio_data: np.ndarray,
        language: str = "ru",
        vad_filter: bool = True,
    ) -> TranscriptionResult:
        """Транскрибировать аудио через Whisper."""
        if not self._initialized or self._model is None:
            raise RuntimeError(
                "WhisperWorker не инициализирован. Вызовите initialize() сначала."
            )

        if audio_data is None or len(audio_data) == 0:
            return TranscriptionResult(text="", duration=0.0)

        segments, info = self._model.transcribe(
            audio_data,
            language=language,
            vad_filter=vad_filter,
            beam_size=2,                        # Ускоряет отклик для живого стрима
            condition_on_previous_text=False,   # Защита от зацикливания на повторах
            initial_prompt=self.initial_prompt, # Подсказка для имен и сленга
        )

        text_parts = []
        total_confidence = 0.0
        segment_list = []

        for seg in segments:
            # Отсеиваем сегменты, где Whisper слышит только фоновый шум
            if seg.no_speech_prob > 0.6:
                continue

            text_parts.append(seg.text)
            total_confidence += seg.avg_logprob
            segment_list.append({
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
                "no_speech_prob": round(seg.no_speech_prob, 3),
            })

        full_text = "".join(text_parts).strip()
        num_segments = len(segment_list) or 1
        avg_confidence = total_confidence / num_segments if segment_list else 0.0
        duration = getattr(info, "duration", len(audio_data) / 16000)

        return TranscriptionResult(
            text=full_text,
            confidence=avg_confidence,
            duration=duration,
            language=info.language or language,
            segments=segment_list,
        )

    def shutdown(self) -> None:
        """Освободить ресурсы модели и очистить память."""
        if self._model is not None:
            del self._model
            self._model = None
            self._initialized = False
            gc.collect()
            print("Whisper модель освобождена")
