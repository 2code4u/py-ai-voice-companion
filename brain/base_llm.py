"""
Абстрактный базовый класс для LLM-модуля.

Позволяет заменить ядро (OpenAI → Anthropic → Ollama → любой другой).
Все реализации должны наследоваться от BaseLLM.
"""

from abc import ABC, abstractmethod
from brain.memory import DialogueMemory
from brain.system_prompt import SYSTEM_PROMPT


class BaseLLM(ABC):
    """Базовый класс для LLM-модулей."""

    def __init__(self, memory: DialogueMemory | None = None, creator_name: str = "Creator"):
        # Форматируем системный промпт с именем создателя
        formatted_prompt = SYSTEM_PROMPT.format(creator_name=creator_name)
        self._creator_name = creator_name
        self.memory = memory or DialogueMemory(formatted_prompt, max_messages=20)

    @abstractmethod
    def generate_response(self, user_input: str, author: str = "viewer") -> tuple[str, str | None]:
        """
        Генерирует ответ на ввод пользователя.

        Args:
            user_input: Текст сообщения.
            author: Имя автора (зритель или создатель).

        Returns:
            (очищенный_текст, emotion_tag) — текст без тегов и извлечённая эмоция
        """
        ...

    @abstractmethod
    def get_emotion_map(self) -> dict[str, str]:
        """
        Возвращает карту тегов эмоций к триггерам аватара.
        Например: {"радость": "happy", "злость": "angry"}
        """
        ...

    @property
    def emotion_map(self) -> dict[str, str]:
        """Совместимость с legacy-кодом."""
        return self.get_emotion_map()
