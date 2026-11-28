"""
Тест TTS модуля — озвучка текста через Gradio+RVC.

Сценарий:
  1. Пользователь вводит текст в терминал
  2. TTS модуль синтезирует аудио
  3. Аудио воспроизводится через виртуальный микрофон

Запуск:
  python -m tests.local_test_tts
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tts.base_tts import BaseTTS
from tts.gradio_tts import GradioTTS


def run_test():
    """Запускает тест TTS-модуля."""
    print("=" * 50)
    print("  ТЕСТ TTS —  AI Втубер")
    print("=" * 50)
    print()
    print("Проверка модуля озвучки:")
    print("  1. Вы вводите текст")
    print("  2. TTS синтезирует и воспроизводит аудио")
    print()
    print("Введите 'выход' или 'quit' для завершения")
    print("-" * 50)

    # Инициализация TTS
    gradio_url = os.environ.get("GRADIO_URL", "http://127.0.0.1:6969")
    virtual_mic = os.environ.get("VIRTUAL_MIC", "CABLE Input")
    tts_voice = os.environ.get("TTS_VOICE", "ru-RU-SvetlanaNeural")

    print(f"\n[TTS] Gradio URL: {gradio_url}")
    print(f"[TTS] Виртуальный микрофон: {virtual_mic}")
    print(f"[TTS] Голос: {tts_voice}")
    print()

    try:
        tts: BaseTTS = GradioTTS(
            gradio_url=gradio_url,
            virtual_mic=virtual_mic,
            voice=tts_voice,
            show_error=True
        )
    except Exception as e:
        print(f"[TTS] Ошибка инициализации: {e}")
        print("[TTS] Проверьте, что Gradio-сервер запущен на {gradio_url}")
        return

    count = 0
    
    while True:
        try:
            text = input("\n[Вы]: ").strip()

            if text.lower() in ("выход", "exit", "quit"):
                print("\n[Система] Тест завершён.")
                break

            if not text:
                continue

            count += 1
            print(f"\n[TTS] #{count} Синтез: '{text}'")

            # Синтез
            audio_path = tts.synthesize(text)
            print(f"[TTS] Аудио сохранено: {audio_path}")

            # Воспроизведение
            print(f"[TTS] Воспроизведение...")
            print(f"[TTS] Устройства вывода: {tts.device_info()}, но на самом деле в активный динамик")
            tts.play_audio(audio_path, toMe=True)
            print("[TTS] Воспроизведение завершено.")

        except KeyboardInterrupt:
            print("\n[Система] Тест прерван.")
            break
        except Exception as e:
            print(f"\n[TTS] Ошибка: {e}")
            print("[TTS] Проверьте, что Gradio-сервер запущен.")


if __name__ == "__main__":
    run_test()
