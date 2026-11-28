"""
Точка входа — инициализация всех модулей и запуск аватара.

Все модули работают через абстракции (BaseLLM, BaseTTS, BaseAvatar, BaseSTT).
"""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv

from avatar.base_avatar import BaseAvatar
from avatar.vtube_avatar import VTubeAvatar

from brain.base_llm import BaseLLM
from brain.openai_llm import OpenAILLM
from brain.stub_llm import StubLLM

from connector.chat_reader import ChatReader, ConsoleChat, TwitchChat, YouTubeChat
from connector.orchestrator import Orchestrator

from stt.base_stt import BaseSTT
from stt.whisper_stt import WhisperSTT  # Ваш переименованный многопроцессорный класс

from tts.base_tts import BaseTTS
from tts.gradio_tts import GradioTTS


def parse_args():
    parser = argparse.ArgumentParser(description="AI Втубер")
    parser.add_argument(
        "--mode",
        choices=["console", "full", "twitch", "youtube"],
        default="full",
        help="Режим работы: full (все модули), console (ручной ввод без STT), twitch, youtube",
    )
    parser.add_argument("--channel", help="Канал Twitch/YouTube")
    parser.add_argument("--video-id", help="ID видео YouTube")
    parser.add_argument("--stub", action="store_true", help="Тестовый режим LLM (случайные фразы)")
    parser.add_argument("--no-stt", action="store_true", help="Запустить без микрофона (STT)")
    parser.add_argument("--no-tts", action="store_true", help="Запустить без озвучки (TTS)")
    parser.add_argument("--no-avatar", action="store_true", help="Запустить без аватара")
    return parser.parse_args()


def load_config() -> dict:
    """Загружает конфигурацию из переменных окружения."""
    load_dotenv()
    return {
        # Настройки локального llama-server (или облачного OpenAI-совместимого API)
        "api_key": os.environ.get("LLM_API_KEY", "sk-no-key-required"),
        "base_url": os.environ.get("LLM_BASE_URL", "http://localhost:9931"),
        "model_name": os.environ.get("LLM_MODEL_NAME", "Энвы модели нет"),
        "llm_timeout": float(os.environ.get("OPENAI_TIMEOUT", "30")),

        # Настройки TTS (озвучка)
        "gradio_url": os.environ.get("GRADIO_URL", "http://127.0.0.1:7860"),
        "virtual_mic": os.environ.get("VIRTUAL_MIC", "CABLE Input"),
        "tts_voice": os.environ.get("TTS_VOICE", "ru-RU-SvetlanaNeural"),

        # Настройки VTube Studio
        "vtube_plugin_id": os.environ.get("VTUBE_PLUGIN_ID", ""),
        "vtube_api_key": os.environ.get("VTUBE_API_KEY", ""),

        # Настройки чатов
        "twitch_token": os.environ.get("TWITCH_OAUTH_TOKEN", ""),
        "twitch_username": os.environ.get("TWITCH_USERNAME", ""),

        # Настройки Whisper STT (отдельный процесс)
        "stt_model": os.environ.get("STT_MODEL_SIZE", "large-v3-turbo"),
        "stt_device": os.environ.get("STT_DEVICE", "cuda"),
        "stt_compute": os.environ.get("STT_COMPUTE_TYPE", "int8_float16"),
        "vad_chunk": float(os.environ.get("VAD_CHUNK_DURATION", "0.1")),
        "vad_threshold": float(os.environ.get("VAD_SILENCE_THRESHOLD", "0.015")),
        "vad_silence_limit": float(os.environ.get("VAD_SILENCE_LIMIT", "1.5")),
        "stt_prompt": os.environ.get(
            "WHISPER_INITIAL_PROMPT",
            "Привет! Как дела на стриме? Привет, чат!",
        ),
        "stt_python_exe": os.environ.get("STT_PYTHON_EXE", ""),
        "stt_bridge_script": os.environ.get("STT_BRIDGE_SCRIPT", ""),

        # Имя создателя (для контекста LLM)
        "creator_name": os.environ.get("CREATOR_NAME", "Creator"),
    }


def _create_shared_modules(
    config: dict, enable_stt: bool = True, enable_tts: bool = True, enable_avatar: bool = True, use_stub: bool = False
) -> tuple[BaseLLM, BaseTTS | None, BaseAvatar | None, BaseSTT | None]:
    """Создаёт общие модули (LLM, TTS, Avatar, WhisperSTT) для любого режима."""
    creator_name = config.get("creator_name", "Creator")

    if use_stub:
        brain: BaseLLM = StubLLM(creator_name=creator_name)
    else:
        # Создание экземпляра класса
        brain = OpenAILLM(
            api_key=config["api_key"],
            base_url=config["base_url"],
            model_name=config["model_name"],
            timeout=config["llm_timeout"],
            creator_name=creator_name,
        )


    tts: BaseTTS | None = None
    if enable_tts:
        tts = GradioTTS(
            config["gradio_url"], config["virtual_mic"], config["tts_voice"]
        )

    avatar: BaseAvatar | None = None
    if enable_avatar and config["vtube_plugin_id"]:
        avatar = VTubeAvatar(
            config["vtube_plugin_id"], config["vtube_api_key"]
        )

    stt: BaseSTT | None = None
    if enable_stt:
        stt = WhisperSTT(
            stt_python_exe=config["stt_python_exe"],
            stt_script_path=config["stt_bridge_script"],
            env_overrides={
                "STT_MODEL_SIZE": config["stt_model"],
                "STT_DEVICE": config["stt_device"],
                "STT_COMPUTE_TYPE": config["stt_compute"],
                "VAD_CHUNK_DURATION": str(config["vad_chunk"]),
                "VAD_SILENCE_THRESHOLD": str(config["vad_threshold"]),
                "VAD_SILENCE_LIMIT": str(config["vad_silence_limit"]),
                "WHISPER_INITIAL_PROMPT": config["stt_prompt"],
            },
        )

    return brain, tts, avatar, stt


def create_orchestrator(
    config: dict, mode: str, channel: str | None = None, video_id: str | None = None,
    enable_stt: bool = True, enable_tts: bool = True, enable_avatar: bool = True, use_stub: bool = False
) -> Orchestrator:
    """Создаёт оркестратор для любого режима."""
    brain, tts, avatar, stt = _create_shared_modules(config, enable_stt, enable_tts, enable_avatar, use_stub)
    creator_name = config["creator_name"]

    if mode in ("console", "full"):
        # Ручной ввод через input() — chat_reader=None
        return Orchestrator(brain, tts, avatar, None, stt=stt, creator_name=creator_name)

    if mode == "twitch":
        chat = ChatReader()
        if config["twitch_token"]:
            chat.add_source(TwitchChat(channel or input("Twitch канал: "), config["twitch_username"], config["twitch_token"]))
        else:
            print("[!] Установите TWITCH_OAUTH_TOKEN в .env для чтения Twitch чата")
            chat.add_source(ConsoleChat())
        return Orchestrator(brain, tts, avatar, chat, stt=stt, creator_name=creator_name)

    if mode == "youtube":
        chat = ChatReader()
        chat.add_source(YouTubeChat(video_id or input("YouTube Video ID: ")))
        return Orchestrator(brain, tts, avatar, chat, stt=stt, creator_name=creator_name)

    print(f"[!] Неизвестный режим: {mode}")
    sys.exit(1)


def main() -> None:
    args = parse_args()
    config = load_config()

    # STT по умолчанию включён только для full/twitch/youtube, выключён для console
    if args.mode == "console":
        enable_stt = False
    else:
        enable_stt = not args.no_stt
    enable_tts = not args.no_tts
    enable_avatar = not args.no_avatar
    use_stub = args.stub

    print("=" * 50)
    print("  AI Втубер")
    print("=" * 50)
    print(f"  Режим:      {args.mode}")
    if use_stub:
        print(f"  LLM API:    Stub (случайные фразы)")
    else:
        print(f"  LLM API:    {config['base_url']} ({config['model_name']})")
    print(f"  Микрофон:   {'Включён (' + config['stt_device'] + ')' if enable_stt else 'Отключён'}")
    print(f"  Озвучка:    {'Включена' if enable_tts else 'Отключена'}")
    print(f"  Аватар:     {'Включён' if enable_avatar and config['vtube_plugin_id'] else 'Отключён'}")
    print("=" * 50)

    orchestrator = create_orchestrator(
        config,
        mode=args.mode,
        channel=args.channel,
        video_id=args.video_id,
        enable_stt=enable_stt,
        enable_tts=enable_tts,
        enable_avatar=enable_avatar,
        use_stub=use_stub,
    )

    try:
        orchestrator.start()
    except KeyboardInterrupt:
        print("\n[!] Получен Ctrl+C, остановка...")
    finally:
        orchestrator.stop()


if __name__ == "__main__":
    main()
