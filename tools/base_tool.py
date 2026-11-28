from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """Базовый класс инструмента, доступного для вызова из LLM."""

    name: str
    description: str
    parameters: dict[str, Any]

    def to_openai_schema(self) -> dict[str, Any]:
        """Возвращает описание инструмента в формате OpenAI Function Calling."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """Выполняет действие и возвращает строковый результат для LLM."""
