"""
Brain module — абстракции и реализации LLM.

Импорты:
  from brain.base_llm import BaseLLM        # Абстрактный базовый класс
  from brain.openai_llm import OpenAILLM     # Реализация через OpenAI API
  from brain.system_prompt import SYSTEM_PROMPT  # Системный промпт
  from brain.memory import DialogueMemory    # Память диалога
"""

from brain.base_llm import BaseLLM
from brain.memory import DialogueMemory
from brain.system_prompt import SYSTEM_PROMPT, EMOTION_TAGS

__all__ = [
    "BaseLLM",
    "DialogueMemory",
    "SYSTEM_PROMPT",
    "EMOTION_TAGS",
    "OpenAILLM",
]
