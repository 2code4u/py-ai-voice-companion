import json
import multiprocessing as mp
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Загружаем собственный .env из папки TTSWhisper (где лежит сам stt_bridge.py)
# override=True гарантирует, что настройки модуля STT имеют приоритет,
# или override=False, если хотите, чтобы главный проект мог их переопределять
stt_env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=stt_env_path, override=False)

# Настройка путей к DLL NVIDIA (если они лежат в CUSTOM_SITE_PACKAGES)
custom_site_packages = os.environ.get("CUSTOM_SITE_PACKAGES", "")

if custom_site_packages:
    if custom_site_packages not in sys.path:
        sys.path.insert(0, custom_site_packages)
    for sub in ("cublas", "cudnn"):
        bin_path = os.path.join(custom_site_packages, "nvidia", sub, "bin")
        if os.path.exists(bin_path):
            os.add_dll_directory(bin_path)
            os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

from tts_whisper.engine import TTSWhisperEngine
from tts_whisper.message import MessageType


def main():
    queue = mp.Queue(maxsize=100)
    engine = TTSWhisperEngine(
        output_queue=queue,
        model_size=os.environ.get("STT_MODEL_SIZE", "large-v3-turbo"),
        device=os.environ.get("STT_DEVICE", "cuda"),
        compute_type=os.environ.get("STT_COMPUTE_TYPE", "int8_float16"),
        chunk_duration=float(os.environ.get("VAD_CHUNK_DURATION", "0.1")),
        silence_threshold=float(os.environ.get("VAD_SILENCE_THRESHOLD", "0.025")),
        silence_limit=float(os.environ.get("VAD_SILENCE_LIMIT", "1.5")),
        language="ru",
        initial_prompt=os.environ.get("WHISPER_INITIAL_PROMPT"),
    )
    engine.start()

    try:
        while engine.is_running:
            try:
                msg = queue.get(timeout=0.2)
            except Exception:
                continue

            if msg.type == MessageType.STT_TEXT and isinstance(msg.data, str):
                # Печатаем строго одну JSON-строку с префиксом для основного проекта
                payload = json.dumps({"type": "stt_text", "text": msg.data}, ensure_ascii=False)
                print(f"@@IPC@@{payload}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        engine.stop()


if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
