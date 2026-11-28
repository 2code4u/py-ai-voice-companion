"""
Модуль памяти диалога.
Хранит историю сообщений, ограничивает контекст, управляет окном памяти.
"""

from typing import List, Dict


class DialogueMemory:
    """Хранилище истории диалога с ограничением контекста."""

    def __init__(self, system_prompt: str, max_messages: int = 20):
        self.max_messages = max_messages
        self.messages: List[Dict] = [
            {"role": "system", "content": system_prompt}
        ]

    def add_user_message(self, content: str, author: str = "viewer"):
        """Добавить сообщение пользователя в формате OpenAI API."""
        # Защита от двойного тега, если caller уже передал "[author]: text"
        prefix = f"[{author}]: "
        formatted = content if content.startswith(prefix) else f"{prefix}{content}"
        self.messages.append({"role": "user", "content": formatted, "author": author,})
        self._trim()

    def add_assistant_message(self, content: str):
        """Добавить ответ ассистента."""
        self.messages.append({"role": "assistant", "content": content})
        self._trim()

    def get_messages(self) -> List[Dict]:
        """Вернуть полную историю для отправки в LLM."""
        return self.messages

    def _trim(self):
        """Ограничить количество сообщений, сохраняя системный промпт."""
        if len(self.messages) > self.max_messages + 1:
            # +1 для системного сообщения
            self.messages = [self.messages[0]] + self.messages[-self.max_messages:]

    def get_raw_history(self, limit: int = 5) -> list[dict]:
        """Возвращает последние N записей истории без system_prompt."""
        history = self.messages[1:]
        return history[-limit:] if limit > 0 else []


    @property
    def message_count(self) -> int:
        """Количество сообщений без системного промпта."""
        return len(self.messages) - 1
