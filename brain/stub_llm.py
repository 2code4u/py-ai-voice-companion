"""
Заглушка LLM — имитирует ответы нейросети случайными фразами.

Используется для тестирования без подключения реального LLM.
Наследуется от BaseLLM, полностью совместима с Orchestrator.
"""

import random
import re
from brain.base_llm import BaseLLM
from brain.memory import DialogueMemory
from brain.system_prompt import EMOTION_TAGS


# ==========================================
# ФРАЗЫ В СТИЛЕ ЕУЛЫ-САН (Цундере Втубер)
# ==========================================
STUB_PHRASES = [
    "[радость] О, привет! Рада тебя видеть! ✨",
    "[спокойствие] Ну привет... Не мешай мне играть.",
    "[злость] Опять ты со своими вопросами... Ладно, говори.",
    "[удивление] Чё?! Серьёзно?! Ты что, правда так думаешь? 😮",
    "[радость] Ахаха, это было смешно! 😂",
    "[грусть] Ну... бывает такое... 🥺",
    "[бессилие] Я уже устала отвечать на всё это... 💤",
    "[спокойствие] Окей, понял. Что дальше?",
    "[радость] Вау, круто! Расскажи ещё! 🎮",
    "[злость] Ты вообще слышишь, что я говорю?! 😤",
    "[удивление] Ничего себе! И ты это всерьёз? 😲",
    "[спокойствие] Хм, интересно... Расскажи подробнее.",
    "[радость] Ооо, ты тоже играешь?! 🎮",
    "[бессилие] Знать бы, за что мне такая зарплата... 😅",
    "[грусть] Ну ладно... Если так сказано, значит так тому и быть...",
    "[радость] Ура! Кто-то зашёл на стрим! 🎉",
    "[злость] Не называй меня кавайной, я не кавайная! ...Хотя ладно, немного кавайная.",
    "[удивление] Ты тоже из России?! Ничего себе! 🇷🇺",
    "[спокойствие] Мм, ну вроде нормальный вопрос. Ладно, отвечу.",
    "[радость] О, новый спонсор! Спасибо, донатер! 💖",
    "[бессилие] Я три часа готовила стрим, а ты пришёл... Ладно, привет.",
    "[злость] Опять лагает! Это из-за тебя, пинг высокий! 😡",
    "[грусть] Когда уже апдейт для моей модели... 🥺",
    "[радость] Ахаха, чат, вы сегодня просто 🔥",
    "[спокойствие] Ну да, согласна. Что тут ещё сказать?",
]


class StubLLM(BaseLLM):
    """Заглушка LLM — имитирует ответы случайными фразами из списка."""

    def __init__(self, memory: DialogueMemory | None = None, creator_name: str = "Creator"):
        super().__init__(memory, creator_name=creator_name)
        self._emotion_tag_pattern = re.compile(r"\[(\w+)\]")

    def generate_response(self, user_input: str, author: str = "viewer") -> tuple[str, str | None]:
        """
        Генерирует ответ из случайной фразы.

        Args:
            user_input: Текст сообщения пользователя.
            author: Имя автора (зритель или создатель).

        Returns:
            (очищенный_текст, emotion_tag) — ответ без тега и тег эмоции.
        """
        formatted_message = f"[{author}]: {user_input}"
        self.memory.add_user_message(formatted_message, author=author)

        phrase = random.choice(STUB_PHRASES)
        emotion = self._extract_emotion(phrase)
        clean_text = self._clean_emotion_tag(phrase)

        self.memory.add_assistant_message(clean_text)

        return clean_text, emotion

    def get_emotion_map(self) -> dict[str, str]:
        """Возвращает карту тегов эмоций для аватара."""
        return EMOTION_TAGS

    def _extract_emotion(self, text: str) -> str | None:
        """Извлекает тег эмоции [тег] из начала текста."""
        match = self._emotion_tag_pattern.match(text)
        if match:
            tag = match.group(1)
            if tag in EMOTION_TAGS:
                return tag
        return None

    def _clean_emotion_tag(self, text: str) -> str:
        """Удаляет тег эмоции [тег] из начала текста."""
        return self._emotion_tag_pattern.sub("", text).strip()
