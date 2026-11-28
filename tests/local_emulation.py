"""
Эмуляция частичной работы приложения.

Сценарий:
  1. Пользователь вводит текст в терминал (имитация сообщения из чата)
  2. "Мозг" возвращает заранее заданный ответ (MockBrain вместо LLM)
  3. TTS модуль озвучивает ответ (MockTTS если Gradio недоступен)
  4. Avatar модуль показывает эмоцию (MockAvatar)
  5. Всё через единый Orchestrator

Запуск:
  python -m tests.emulation
"""

import os
import re
import sys

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from brain.base_llm import BaseLLM
from brain.memory import DialogueMemory
from brain.system_prompt import SYSTEM_PROMPT, EMOTION_TAGS
from tts.base_tts import BaseTTS
from avatar.base_avatar import BaseAvatar
from connector.chat_reader import ChatReader
from connector.orchestrator import Orchestrator


# ==========================================
# MOCK-РЕАЛИЗАЦИИ (работают без внешних сервисов)
# ==========================================

class MockBrain(BaseLLM):
    """Заглушка LLM — имитирует ответы Еулы-Сан без подключения к API."""

    def __init__(self):
        super().__init__(DialogueMemory(SYSTEM_PROMPT))
        self._responses = {
            "привет": "Привет, зритель! [радость] Рад тебя видеть на стриме!",
            "как дела": "Нормально, играю в аниме-игру. [спокойствие] А у тебя как?",
            "что делаешь": "Сейчас стримлю, общаюсь с чатом. [радость] Не скучно!",
            "кто ты": "Я девушка-волшебница и втубер! [удивление] Не веришь?",
            "пока": "До встречи, зритель! [грусть] Заходи ещё, а то скучно одной...",
        }

    def generate_response(self, user_input: str) -> tuple[str, str | None]:
        text_lower = user_input.lower().strip()
        for key, response in self._responses.items():
            if key in text_lower:
                return self._parse_response(response)
        default = "[спокойствие] Хм, интересная мысль. Расскажи подробнее!"
        return self._parse_response(default)

    def get_emotion_map(self) -> dict[str, str]:
        return EMOTION_TAGS

    def _parse_response(self, text: str) -> tuple[str, str | None]:
        match = re.match(r"\[(\w+)\]", text)
        emotion = match.group(1) if match else None
        clean_text = re.sub(r"\[\w+\]", "", text).strip()
        return clean_text, emotion


class MockTTS(BaseTTS):
    """Заглушка TTS — имитирует озвучку без Gradio-сервера."""

    def __init__(self, voice: str = "ru-RU-SvetlanaNeural"):
        self.voice = voice
        self._last_audio_path = None

    def synthesize(self, text: str) -> str:
        print(f"  [MockTTS] Синтез голоса ({self.voice}): '{text}'")
        self._last_audio_path = f"/tmp/mock_tts_{len(text)}ch.wav"
        return self._last_audio_path

    def play_audio(self, audio_data: str):
        print(f"  [MockTTS] Воспроизведение: {audio_data}")


class MockAvatar(BaseAvatar):
    """Заглушка Avatar — имитирует эмоции без VTube Studio."""

    def __init__(self):
        self.connected = False
        self._emotions = []
        self._mouth_open = 0.0

    def connect(self) -> bool:
        print("  [MockAvatar] Подключено к виртуальной модели")
        self.connected = True
        return True

    def set_emotion(self, emotion: str):
        print(f"  [MockAvatar] Эмоция: {emotion}")
        self._emotions.append(emotion)

    def set_mouth_open(self, value: float, transition_ms: int = 100):
        self._mouth_open = value


# ==========================================
# ОСНОВНОЙ ЦИКЛ ЭМУЛЯЦИИ
# ==========================================

def run_emulation():
    """Запускает эмуляцию работы аватара через Orchestrator."""
    print("=" * 50)
    print("  ЭМУЛЯЦИЯ —  AI Втубер")
    print("=" * 50)
    print()
    print("Все модули работают через абстракции (BaseLLM, BaseTTS, BaseAvatar).")
    print("Внешние сервисы (Gradio, VTube Studio) не нужны.")
    print()
    print("Доступные фразы для теста:")
    for key in MockBrain()._responses:
        print(f"  — '{key}'")
    print()
    print("Введите 'выход' или 'quit' для завершения")
    print("-" * 50)

    # Инициализация модулей через абстракции
    brain: BaseLLM = MockBrain()
    tts: BaseTTS = MockTTS()
    avatar: BaseAvatar = MockAvatar()
    chat = ChatReader()

    # Создаём Orchestrator — он работает с абстракциями
    orchestrator = Orchestrator(brain, tts, avatar, chat)

    dialogue_count = 0

    while True:
        try:
            user_input = input("\n[Чат] Вы: ").strip()

            if user_input.lower() in ("выход", "exit", "quit"):
                print("\n[Система] Эмуляция завершена.")
                break

            if not user_input:
                continue

            dialogue_count += 1
            print(f"\n[Эмуляция] Сообщение #{dialogue_count}")

            # Запуск цикла обработки через Orchestrator
            orchestrator.process_manual_input(user_input)

        except KeyboardInterrupt:
            print("\n[Система] Эмуляция прервана.")
            break
        except Exception as e:
            print(f"\n[Система] Ошибка: {e}")


# ==========================================
# ПРИМЕР: Как заменить Mock на реальное ядро
# ==========================================

"""
# 1. Заменить Brain на OpenAI:
#    from brain.openai_llm import OpenAILLM
#    brain: BaseLLM = OpenAILLM(
#        api_key=os.environ["LLM_API_KEY"],
#        base_url=os.environ.get("LLM_BASE_URL", "https://router.huggingface.co/v1"),
#        model_name=os.environ.get("LLM_MODEL_NAME", "nvidia/Qwen3-Nemotron-14B-BRRM:featherless-ai"),
#    )

# 2. Заменить TTS на Gradio:
#    from tts.gradio_tts import GradioTTS
#    tts: BaseTTS = GradioTTS(
#        gradio_url=os.environ.get("GRADIO_URL", "http://127.0.0.1:7860"),
#        virtual_mic=os.environ.get("VIRTUAL_MIC", "CABLE Input"),
#    )

# 3. Заменить Avatar на VTube Studio:
#    from avatar.vtube_avatar import VTubeAvatar
#    avatar: BaseAvatar = VTubeAvatar(
#        plugin_id=os.environ["VTube_PLUGIN_ID"],
#        api_key=os.environ["VTube_API_KEY"],
#    )

# 4. Orchestrator НЕ МЕНЯЕТСЯ — только аргументы конструктора:
#    orchestrator = Orchestrator(brain, tts, avatar, chat)
"""


if __name__ == "__main__":
    run_emulation()
