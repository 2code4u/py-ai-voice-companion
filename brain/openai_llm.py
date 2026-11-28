import re
from openai import OpenAI
from brain.base_llm import BaseLLM
from brain.memory import DialogueMemory
from brain.system_prompt import SYSTEM_PROMPT, EMOTION_TAGS
from tools.memory_tools import GetRecentMemoryTool
from tools.registry import ToolRegistry


class OpenAILLM(BaseLLM):
    """LLM-модуль на базе OpenAI-совместимого API."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model_name: str,
        system_prompt: str = SYSTEM_PROMPT,
        memory: DialogueMemory | None = None,
        tool_registry: ToolRegistry | None = None,
        max_messages: int = 20,
        max_tokens: int = 350,
        timeout: float = 30.0,
        creator_name: str = "Дио",
    ):
        mem = memory or DialogueMemory(system_prompt, max_messages)
        super().__init__(mem, creator_name=creator_name)
        
        if tool_registry is None:
            tool_registry = ToolRegistry()
            tool_registry.register(GetRecentMemoryTool(self.memory))

        self.tool_registry = tool_registry

        self.client = OpenAI(api_key=api_key, base_url=base_url.rstrip("/"), timeout=timeout)
        self.model_name = model_name
        self.max_tokens = max_tokens

        self._think_pattern = re.compile(r"<think>.*?</think>", flags=re.DOTALL)
        self._emotion_tag_pattern = re.compile(r"^\s*\[(\w+)\]\s*")
        self._action_pattern = re.compile(r"\*[^*]+\*")
        self._tech_tag_pattern = re.compile(r"\[[^\]]*\([^\)]*\)[^\]]*\]")


    def generate_response(self, user_input: str, author: str = "viewer") -> tuple[str, str | None]:
        """Генерирует ответ через LLM."""
        
        self.memory.add_user_message(user_input, author=author)

        messages = list(self.memory.get_messages())
        tools_schema = self.tool_registry.get_schemas() if self.tool_registry else None

        # Максимум 2 итерации: 0-я для вызова инструмента, 1-я для финального ответа голосом
        for step in range(2):
            current_tools = tools_schema if (step == 0 and tools_schema) else None
            current_temp = 0.3 if (step == 0 and current_tools) else 0.75
            try:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    tools=current_tools,
                    max_tokens=self.max_tokens,
                    temperature=current_temp,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                )
            except Exception:
                if self.memory.message_count > 0 and self.memory.messages[-1]["role"] == "user":
                    self.memory.messages.pop()
                raise

            msg = response.choices[0].message

            # На 0-м шаге разрешаем вызов инструмента
            if step == 0 and getattr(msg, "tool_calls", None) and self.tool_registry:
                messages.append(msg.model_dump(exclude_none=True))
                for tc in msg.tool_calls:
                    tool_result = self.tool_registry.execute(tc.function.name, tc.function.arguments)
                    print(f"[Tool] {tc.function.name}({tc.function.arguments}) -> {len(tool_result)} байт")
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_result,
                    })
                continue

            # Финальный текстовый ответ (на 0-м шаге без инструмента или на 1-м после инструмента)
            raw_content = msg.content or ""
            ai_response = self._think_pattern.sub("", raw_content).strip()
            if not ai_response:
                return "", None

            self.memory.add_assistant_message(ai_response)
            emotion = self._extract_emotion(ai_response)
            clean_text = self._clean_for_tts(ai_response)

            return clean_text, emotion

        return "", None

    def get_emotion_map(self) -> dict[str, str]:
        """Возвращает карту тегов эмоций."""
        return EMOTION_TAGS

    def _extract_emotion(self, text: str) -> str | None:
        """Извлекает тег эмоции [тег] из начала текста."""
        match = self._emotion_tag_pattern.match(text)
        if match:
            tag = match.group(1)
            if tag in EMOTION_TAGS:
                return tag
        return None

    def _clean_for_tts(self, text: str) -> str:
        """Удаляет тег эмоции в начале и ролевые действия *в звёздочках*. а так же ник автора в скобочках"""
        text = self._emotion_tag_pattern.sub("", text, count=1)
        text = self._action_pattern.sub("", text)
        text = self._tech_tag_pattern.sub("", text)

        return " ".join(text.split()).strip()
