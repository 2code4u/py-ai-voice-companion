import json
from typing import Any
from brain.memory import DialogueMemory
from tools.base_tool import BaseTool


class GetRecentMemoryTool(BaseTool):
    """Инструмент для просмотра последних сообщений из истории в сыром формате."""

    name = "get_recent_messages"
    description = (
        "ОБЯЗАТЕЛЬНО вызывай эту функцию каждый раз, когда создатель просит "
        "показать, вывести, проверить или прочитать историю сообщений, логи или память диалога "
        "(слова: 'покажи сообщения', 'выведи память', 'история', 'логи', 'что в памяти'). "
        "Выполняет дамп JSON в консоль."
    )
    parameters = {
        "type": "object",
        "properties": {
            "limit": {
                "type": "integer",
                "description": "Количество последних сообщений (по умолчанию 5, максимум 20).",
                "default": 5,
            }
        },
        "required": [],
    }

    def __init__(self, memory: DialogueMemory):
        self.memory = memory

    def execute(self, limit: int = 5) -> str:
        limit = max(1, min(int(limit), 20))
        raw_json = json.dumps(self.memory.get_raw_history(limit), ensure_ascii=False, indent=2)
        print(f"\n[Memory Dump ({limit})]:\n{raw_json}\n")
        return raw_json
