"""Основной движок TTSWhisper — объединяет захват, транскрипцию и анализ."""

from __future__ import annotations

import multiprocessing as mp
import os
import threading
import time

import numpy as np

from .analyzer import TextAnalyzer
from .message import AudioMessage, MessageType
from .recorder import AudioRecorder
from .whisper_worker import WhisperWorker


def _vad_param(name: str, default: float) -> float:
    """Прочитать параметр VAD из env или вернуть дефолт."""
    return float(os.environ.get(name, str(default)))


class TTSWhisperEngine:
    """Основной класс — объединяет захват, транскрипцию и анализ."""

    def __init__(
        self,
        output_queue: mp.Queue,
        model_size: str = "large-v3-turbo",
        device: str = "cuda",
        compute_type: str = "int8_float16",
        chunk_duration: float = _vad_param("VAD_CHUNK_DURATION", 0.1),
        silence_threshold: float = _vad_param("VAD_SILENCE_THRESHOLD", 0.025),
        silence_limit: float = _vad_param("VAD_SILENCE_LIMIT", 1.0),
        language: str = "ru",
        initial_prompt: str | None = None,
    ):
        self.output_queue = output_queue
        self.language = language

        # 1. Инициализируем компоненты с согласованными параметрами
        self.recorder = AudioRecorder(
            chunk_duration=chunk_duration,
            silence_threshold=silence_threshold,
            silence_limit=silence_limit,
        )
        self.whisper = WhisperWorker(
            model_size=model_size,
            device=device,
            compute_type=compute_type,
            initial_prompt=initial_prompt,
        )
        self.analyzer = TextAnalyzer(language=language)

        self._running = False
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        """Запустить движок в фоновом потоке."""
        if self._running:
            return

        self.whisper.initialize()
        self.recorder.start()

        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        print("[Engine] TTSWhisperEngine запущен")

    def stop(self) -> None:
        """Безопасно остановить движок и освободить VRAM."""
        if not self._running:
            return

        self._running = False
        self.recorder.stop()

        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None

        self.whisper.shutdown()
        print("[Engine] TTSWhisperEngine остановлен")

    def send_message(self, message: AudioMessage) -> None:
        """Отправить сообщение в multiprocessing.Queue."""
        try:
            self.output_queue.put(message, timeout=1.0)
        except Exception as e:
            print(f"[Engine] Ошибка отправки в queue: {e}")

    def _run_loop(self) -> None:
        """Основной цикл: получение фразы -> транскрипция -> фильтр -> отправка."""
        while self._running:
            try:
                phrase = self.recorder.get_last_phrase()
                if phrase is not None and len(phrase) > 0:
                    self._process_phrase(phrase)
                else:
                    time.sleep(0.02)
            except Exception as e:
                print(f"[Engine] Ошибка в цикле обработки: {e}")
                time.sleep(0.2)

    def _process_phrase(self, phrase: np.ndarray) -> None:
        """Обработать готовую фразу с учётом всех проверок."""
        # 1. Транскрибируем с включённым Silero VAD
        try:
            transcription = self.whisper.transcribe(
                phrase,
                language=self.language,
                vad_filter=True,
            )
        except Exception as e:
            print(f"[Engine] Ошибка транскрипции: {e}")
            return

        if transcription.is_empty:
            return

        # 2. Прогоняем через обновлённый TextAnalyzer (проверка на галлюцинации и уверенность)
        analysis = self.analyzer.analyze(transcription)
        if not analysis.is_valid:
            return

        # 3. Отправляем сырое аудио (только для подтверждённой живой речи)
        self.send_message(AudioMessage(
            type=MessageType.RAW_AUDIO,
            data=phrase.tobytes(),
            metadata={"duration": round(len(phrase) / self.recorder.sample_rate, 3)},
        ))

        # 4. Отправляем чистый распознанный текст (правильное имя STT_TEXT)
        self.send_message(AudioMessage(
            type=MessageType.STT_TEXT,
            data=analysis.text,
            metadata={
                "confidence": round(analysis.confidence, 3),
                "is_question": analysis.is_question,
                "language": transcription.language,
                "duration": round(transcription.duration, 3),
            },
        ))

        # 5. Отправляем полный JSON-анализ
        self.send_message(self.analyzer.create_message(analysis))
