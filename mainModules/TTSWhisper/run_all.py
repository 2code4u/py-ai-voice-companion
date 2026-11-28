"""Запуск обоих процессов: A (Engine) и B (Subscriber).

Использует multiprocessing для запуска двух процессов, связанных через Queue.
"""

from __future__ import annotations

import multiprocessing as mp
import os
import sys
import time

# Гарантируем доступность нестандартных пакетов для всех дочерних процессов
custom_site_packages = os.environ.get("CUSTOM_SITE_PACKAGES", "")
if custom_site_packages and custom_site_packages not in sys.path:
    sys.path.insert(0, custom_site_packages)


def main() -> None:
    """Запустить оба процесса и управлять их жизненным циклом."""
    # Импортируем целевые функции строго внутри main(), чтобы при spawn
    # процессы не тянули лишние зависимости друг друга на старте
    from run_tts import run_engine
    from neighbor_example import run_subscriber

    print("=" * 60, flush=True)
    print("TTSWhisper — Запуск обоих процессов (A + B)", flush=True)
    print("=" * 60, flush=True)

    queue = mp.Queue(maxsize=100)

    process_a = mp.Process(
        target=run_engine,
        args=(queue,),
        name="TTSWhisper-Engine",
    )
    process_b = mp.Process(
        target=run_subscriber,
        args=(queue,),
        name="TTSWhisper-Subscriber",
    )

    process_a.start()
    print("[Launcher] Процесс A (Engine) запущен", flush=True)

    process_b.start()
    print("[Launcher] Процесс B (Subscriber) запущен", flush=True)

    print("\nГоворите в микрофон (нажмите Ctrl+C для корректной остановки)...\n", flush=True)

    try:
        # Следим за обоими процессами; если один упал — останавливаем второй
        while process_a.is_alive() and process_b.is_alive():
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\n[Launcher] Получен Ctrl+C, ждём мягкого завершения процессов...", flush=True)
    finally:
        # Даём процессам 5 секунд отработать свои блоки finally (вывести статистику, закрыть микрофон)
        process_a.join(timeout=5.0)
        process_b.join(timeout=5.0)

        # Если кто-то всё же завис — завершаем принудительно
        if process_a.is_alive():
            print("[Launcher] Принудительная остановка Процесса A...", flush=True)
            process_a.terminate()
            process_a.join()

        if process_b.is_alive():
            print("[Launcher] Принудительная остановка Процесса B...", flush=True)
            process_b.terminate()
            process_b.join()

        print("[Launcher] Все процессы успешно остановлены.", flush=True)


if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
