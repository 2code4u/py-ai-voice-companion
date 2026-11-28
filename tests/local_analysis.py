"""
Анализ параметров STT и TTS модулей.

Сценарий:
  1. Создаётся оркестратор (в нём создаются и инициализируются модули)
  2. Выводятся параметры готовых экземпляров, заданные в .env-файлах
  3. Оркестратор останавливается и процесс завершается

Запуск:
  python -m tests.local_analysis
"""

import os
import sys
import dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import create_console_mode, load_config


def _read_env_keys(path: str) -> dict[str, str]:
    """Читает .env-файл и возвращает словарь ключ-значение."""
    result: dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                result[key.strip()] = value.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return result


def _resolve(instance, path: list) -> str:
    """Спускается по пути атрибутов, возвращает строку."""
    if instance is None:
        return "(недоступно)"
    if not path:
        return "(не задано)"
    try:
        obj = instance
        for p in path:
            if isinstance(obj, dict):
                obj = obj[p]
            else:
                obj = getattr(obj, p)
        return obj
    except (AttributeError, TypeError, KeyError):
        return "(не найдено)"


def run_analysis():
    """Создаёт оркестратор, выводит параметры готовых модулей, останавливает."""
    root_env = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    stt_env = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "mainModules", "TTSWhisper", ".env"
    )

    # Загружаем .env
    dotenv.load_dotenv(root_env, override=True)
    dotenv.load_dotenv(stt_env, override=True)

    config = load_config()
    root_keys = _read_env_keys(root_env)
    stt_keys = _read_env_keys(stt_env)

    # Создаём оркестратор (в нём создаются и инициализируются модули)
    orchestrator = create_console_mode(config, enable_stt=True, use_stub=False)

    print("\n" + "=" * 60)
    print("  ANALYSIS: Параметры готовых модулей (из .env)")
    print("=" * 60)

    tts = orchestrator.tts
    stt = orchestrator.stt

    # Mapping: env_key → (instance, attr_path)
    root_mapping: dict[str, tuple] = {
        "GRADIO_URL":       (tts, ["gradio_url"]),
        "TTS_VOICE":        (tts, ["voice"]),
        "VIRTUAL_MIC":      (tts, ["virtual_mic"]),
        "STT_PYTHON_EXE":   (stt, ["stt_python_exe"]) if stt else (None, []),
        "STT_BRIDGE_SCRIPT": (stt, ["stt_script_path"]) if stt else (None, []),
        "STT_DEVICE":       (stt, ["env_overrides", "STT_DEVICE"]) if stt else (None, []),
    }

    stt_mapping: dict[str, tuple] = {
        "CUSTOM_SITE_PACKAGES":   (stt_keys, ["CUSTOM_SITE_PACKAGES"]),
        "MODEL_DOWNLOAD_ROOT":    (stt_keys, ["MODEL_DOWNLOAD_ROOT"]),
        "WHISPER_INITIAL_PROMPT": (stt, ["env_overrides", "WHISPER_INITIAL_PROMPT"]) if stt else (None, []),
        "VAD_SILENCE_THRESHOLD":  (stt, ["env_overrides", "VAD_SILENCE_THRESHOLD"]) if stt else (None, []),
        "VAD_SILENCE_LIMIT":      (stt, ["env_overrides", "VAD_SILENCE_LIMIT"]) if stt else (None, []),
        "VAD_CHUNK_DURATION":     (stt, ["env_overrides", "VAD_CHUNK_DURATION"]) if stt else (None, []),
    }

    # --- Root .env ---
    print("\n[Root .env]")
    for key in sorted(root_keys):
        if key not in root_mapping:
            continue
        instance, path = root_mapping[key]
        val = _resolve(instance, path)
        print(f"  {key:<30} = {val}")

    # --- STT .env ---
    print("\n[STT .env]")
    for key in sorted(stt_keys):
        if key not in stt_mapping:
            continue
        instance, path = stt_mapping[key]
        val = _resolve(instance, path)
        print(f"  {key:<30} = {val}")

    print("\n" + "=" * 60)
    print("  Анализ завершён.")
    print("=" * 60)

    # Останавливаем оркестратор и все модули
    orchestrator.stop()


if __name__ == "__main__":
    run_analysis()
