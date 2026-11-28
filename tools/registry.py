import json
from typing import Any
from tools.base_tool import BaseTool


class ToolRegistry:
    """Хранилище и диспетчер всех инструментов втубера."""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get_schemas(self) -> list[dict[str, Any]]:
        return [tool.to_openai_schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments_json: str) -> str:
        tool = self._tools.get(name)
        if not tool:
            return f"Ошибка: инструмент '{name}' не найден."

        try:
            kwargs = json.loads(arguments_json) if arguments_json else {}
            return tool.execute(**kwargs)
        except Exception as e:
            return f"Ошибка выполнения '{name}': {e}"
