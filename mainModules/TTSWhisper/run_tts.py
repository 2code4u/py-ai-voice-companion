"""Процесс A — TTSWhisper Engine (тестовый запуск с замером эффективности)."""

from __future__ import annotations

import multiprocessing as mp
import os
import signal
import sys
import threading
import time

# 1. Настройка путей до любых сторонних импортов
custom_site_packages = os.environ.get("CUSTOM_SITE_PACKAGES", "")
if custom_site_packages:
    if custom_site_packages not in sys.path:
        sys.path.insert(0, custom_site_packages)

    nvidia_bins = [
        os.path.join(custom_site_packages, "nvidia", "cublas", "bin"),
        os.path.join(custom_site_packages, "nvidia", "cudnn", "bin"),
    ]
    for bin_path in nvidia_bins:
        if os.path.exists(bin_path):
            os.add_dll_directory(bin_path)
            os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

from tts_whisper import TTSWhisperEngine
from tts_whisper.message import MessageType


def _debug_queue_consumer(queue: mp.Queue, stop_event: threading.Event) -> None:
    """Читает очередь в тестовом режиме, чтобы она не переполнялась, и печатает метрики."""
    while not stop_event.is_set():
        try:
            msg = queue.get(timeout=0.2)
        except Exception:
            continue

        if msg.type == MessageType.RAW_AUDIO:
            dur = msg.metadata.get("duration", 0.0)
            print(f"[RAW_AUDIO] Размер: {len(msg.data)} байт | Длительность речи: {dur:.2f} сек")
        elif msg.type == MessageType.STT_TEXT:
            conf = msg.metadata.get("confidence", 0.0)
            print(f"[STT_TEXT ] ({conf:.2f}): {msg.data}")
        else:
            print(f"[{msg.type.name}]: {msg.data}")


def run_engine(queue: mp.Queue) -> None:
    """Запустить TTSWhisperEngine."""
    engine = TTSWhisperEngine(
        output_queue=queue,
        model_size="large-v3-turbo",
        device="cuda",
        compute_type="int8_float16",
        chunk_duration=float(os.environ.get("VAD_CHUNK_DURATION", "0.1")),
        silence_threshold=float(os.environ.get("VAD_SILENCE_THRESHOLD", "0.025")),
        silence_limit=float(os.environ.get("VAD_SILENCE_LIMIT", "1.0")),
        language="ru",
        initial_prompt=os.environ.get("WHISPER_INITIAL_PROMPT"),
    )

    def signal_handler(signum, frame):
        print(f"\nПолучен сигнал {signum}, остановка...")
        engine.stop()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    engine.start()

    try:
        while engine.is_running:
            time.sleep(0.2)
    finally:
        engine.stop()

def main() -> None:
    """Точка входа для автономного запуска Процесса A."""
    queue = mp.Queue(maxsize=100)
    stop_consumer = threading.Event()

    # Запускаем фоновый читатель очереди, чтобы она не забилась при тесте
    consumer_thread = threading.Thread(
        target=_debug_queue_consumer,
        args=(queue, stop_consumer),
        daemon=True,
    )
    consumer_thread.start()

    print("=" * 60)
    print("TTSWhisper — Процесс A (Engine)")
    print("=" * 60)
    print("Говорите в микрофон (Ctrl+C для выхода)...")
    print("-" * 60)

    try:
        run_engine(queue)
    finally:
        stop_consumer.set()
        consumer_thread.join(timeout=1.0)


if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
