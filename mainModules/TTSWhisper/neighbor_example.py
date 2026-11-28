"""Процесс B — Соседний процесс (подписчик / эмулятор LLM).

Читает данные из multiprocessing.Queue и обрабатывает их.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import signal
import sys
import time
from queue import Empty

# Подключаем нестандартную папку с пакетами, если она задана в env
custom_site_packages = os.environ.get("CUSTOM_SITE_PACKAGES", "")
if custom_site_packages and custom_site_packages not in sys.path:
    sys.path.insert(0, custom_site_packages)

from tts_whisper.message import AudioMessage, MessageType


def run_subscriber(queue: mp.Queue) -> None:
    """Подписаться на данные из Queue и обрабатывать их в реальном времени."""
    print("=" * 60, flush=True)
    print("TTSWhisper — Процесс B (Subscriber / Эмулятор LLM)", flush=True)
    print("=" * 60, flush=True)
    print("Ожидание данных из очереди...", flush=True)
    print("-" * 60, flush=True)

    running = True

    def signal_handler(signum, frame):
        nonlocal running
        print(f"\n[Subscriber] Получен сигнал {signum}, завершение...", flush=True)
        running = False

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    stats = {
        MessageType.RAW_AUDIO.value: 0,
        MessageType.STT_TEXT.value: 0,
        MessageType.ANALYSIS.value: 0,
    }

    try:
        while running:
            try:
                # Короткий таймаут обеспечивает мгновенную реакцию на Ctrl+C
                message: AudioMessage = queue.get(timeout=0.1)
            except (Empty, InterruptedError, OSError):
                # Если очередь пуста или ожидание прервано сигналом Ctrl+C —
                # просто идём на следующую итерацию, где while running сам завершит цикл
                continue

            # Замеряем задержку передачи между процессами (в миллисекундах)
            latency_ms = (time.time() - message.timestamp) * 1000

            if message.type.value in stats:
                stats[message.type.value] += 1

            if message.type == MessageType.RAW_AUDIO:
                _handle_raw_audio(message, latency_ms)
            elif message.type == MessageType.STT_TEXT:
                _handle_stt_text(message, latency_ms)
            elif message.type == MessageType.ANALYSIS:
                _handle_analysis(message, latency_ms)
            elif message.type == MessageType.SPEECH_STARTED:
                print("[EVENT] Начало речи (можно прерывать озвучку TTS)", flush=True)

    except KeyboardInterrupt:
        print("\n[Subscriber] KeyboardInterrupt, остановка...", flush=True)
    finally:
        print("\n" + "=" * 60, flush=True)
        print("Итоговая статистика Процесса B:", flush=True)
        for msg_type, count in stats.items():
            print(f"  {msg_type}: {count}", flush=True)
        print("=" * 60, flush=True)


def _handle_raw_audio(message: AudioMessage, latency_ms: float) -> None:
    """Обработать бинарное аудио."""
    data_len = len(message.data) if isinstance(message.data, bytes) else 0
    duration = message.metadata.get("duration", 0.0)
    print(
        f"[RAW_AUDIO] {data_len} байт | длит: {duration:.2f}с | задержка IPC: {latency_ms:.2f} мс",
        flush=True,
    )


def _handle_stt_text(message: AudioMessage, latency_ms: float) -> None:
    """Обработать чистый STT-текст для подачи в LLM."""
    text = message.data if isinstance(message.data, str) else ""
    confidence = message.metadata.get("confidence", 0.0)
    is_question = message.metadata.get("is_question", False)
    q_tag = " [ВОПРОС]" if is_question else ""

    print(
        f"[STT_TEXT ]{q_tag} (conf={confidence:.2f}, IPC={latency_ms:.2f} мс): «{text}»",
        flush=True,
    )


def _handle_analysis(message: AudioMessage, latency_ms: float) -> None:
    """Обработать актуальный JSON-анализ из обновлённого TextAnalyzer."""
    if not isinstance(message.data, str):
        print("[ANALYSIS ] Неверный формат данных", flush=True)
        return

    try:
        analysis = json.loads(message.data)
        text = analysis.get("text", "")
        words = analysis.get("word_count", 0)
        is_valid = analysis.get("is_valid", False)
        is_question = analysis.get("is_question", False)
        conf = analysis.get("confidence", 0.0)

        print(
            f"[ANALYSIS ] valid={is_valid} | вопрос={is_question} | слов={words} | conf={conf:.2f}\n"
            f"            Текст для LLM: {text}",
            flush=True,
        )
    except json.JSONDecodeError:
        print("[ANALYSIS ] Ошибка парсинга JSON", flush=True)


def main() -> None:
    """Тестовый запуск связки: Процесс А (Whisper) -> Queue -> Процесс B (Subscriber)."""
    from run_tts import run_engine

    shared_queue = mp.Queue(maxsize=100)

    # Запускаем Процесс А (Whisper) в фоне
    proc_a = mp.Process(target=run_engine, args=(shared_queue,), daemon=True)
    proc_a.start()

    try:
        # В текущем процессе запускаем подписчика (Процесс B)
        run_subscriber(shared_queue)
    finally:
        # Даём Процессу А 5 секунд мягко завершить работу после получения Ctrl+C
        proc_a.join(timeout=5.0)
        if proc_a.is_alive():
            proc_a.terminate()
            proc_a.join()



if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
