"""Захват аудио с микрофона через sounddevice."""

from __future__ import annotations

import os
import threading

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000
CHANNELS = 1
DTYPE = "float32"


class AudioRecorder:
    """Захват аудио с микрофона с фразовой детекцией (VAD)."""

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        channels: int = CHANNELS,
        dtype: str = DTYPE,
        chunk_duration: float = float(os.environ.get("VAD_CHUNK_DURATION", "0.1")),
        silence_threshold: float = float(os.environ.get("VAD_SILENCE_THRESHOLD", "0.025")),
        silence_limit: float = float(os.environ.get("VAD_SILENCE_LIMIT", "1.0")),
        device_index: int | None = None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.dtype = np.dtype(dtype)
        self.chunk_duration = chunk_duration
        self.silence_threshold = silence_threshold
        self.silence_limit = silence_limit
        self.device_index = device_index

        self._audio_buffer: list[np.ndarray] = []
        self._ready_phrases: list[np.ndarray] = []  # Очередь готовых фраз
        self._is_speaking = False
        self._silent_time = 0.0
        self._stream: sd.InputStream | None = None
        self._running = False
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def device_name(self) -> str:
        try:
            return str(sd.query_devices(self.device_index, kind='input')['name'])
        except Exception:
            return "Unknown"

    def start(self) -> None:
        if self._running:
            return
        device = sd.query_devices(self.device_index, kind='input')
        print(f"[Recorder] Микрофон: {device['name']}")
        
        # Явно задаем blocksize на основе chunk_duration
        blocksize = int(self.sample_rate * self.chunk_duration)
        
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype=self.dtype,
            blocksize=blocksize,
            device=self.device_index,
            callback=self._audio_callback,
        )
        self._stream.start()
        self._running = True
        print("[Recorder] Захват запущен")

    def stop(self) -> None:
        if not self._running:
            return
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self._running = False
        print("[Recorder] Захват остановлен")

    def get_last_phrase(self) -> np.ndarray | None:
        """Забирает самую старую готовую фразу из очереди."""
        with self._lock:
            if not self._ready_phrases:
                return None
            return self._ready_phrases.pop(0)

    def get_last_phrase_raw(self) -> bytes | None:
        """Получить готовую фразу в bytes."""
        phrase = self.get_last_phrase()
        return phrase.tobytes() if phrase is not None else None

    def _audio_callback(self, indata: np.ndarray, frames: int,
                        time_info: dict, status: sd.CallbackFlags) -> None:
        if status:
            return
        audio = indata[:, 0]
        volume = float(np.linalg.norm(audio) / np.sqrt(len(audio)))
        
        # Реальная длительность пришедшего куска звука в секундах
        actual_duration = frames / self.sample_rate

        with self._lock:
            if volume > self.silence_threshold:
                self._is_speaking = True
                self._silent_time = 0.0
                self._audio_buffer.append(audio.copy())
            elif self._is_speaking:
                self._audio_buffer.append(audio.copy())
                self._silent_time += actual_duration

                # Тишина превысила limit — сохраняем фразу и ПОЛНОСТЬЮ сбрасываем состояние
                if self._silent_time >= self.silence_limit:
                    if self._audio_buffer:
                        full_phrase = np.concatenate(self._audio_buffer).flatten()
                        self._ready_phrases.append(full_phrase)
                    
                    # Обязательный сброс всех флагов!
                    self._audio_buffer = []
                    self._is_speaking = False
                    self._silent_time = 0.0
