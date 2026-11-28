"""Фильтрация галлюцинаций Whisper и подготовка метаданных для LLM."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from .message import AudioMessage, MessageType
from .whisper_worker import TranscriptionResult

# Типичные фантомные фразы, которые Whisper генерирует на тишину или музыку
HALLUCINATION_PHRASES = {
    "субтитры сделал dimatorzok",
    "субтитры создавал dimatorzok",
    "продолжение следует",
    "спасибо за просмотр",
    "подписывайтесь на канал",
    "редактор субтитров",
    "субтитры подогнал",
    "Спасибо за субтитры Алексею Дубровскому!",
    "Редактор субтитров А.Семкин Корректор А.Егорова",
    
}


@dataclass(slots=True)
class AnalysisResult:
    """Результат проверки и подготовки текста для LLM."""
    text: str
    is_valid: bool
    is_question: bool
    word_count: int
    confidence: float
    timestamp: float = field(default_factory=time.time)

    def to_json(self) -> str:
        return json.dumps({
            "text": self.text,
            "is_valid": self.is_valid,
            "is_question": self.is_question,
            "word_count": self.word_count,
            "confidence": round(self.confidence, 3),
            "timestamp": self.timestamp,
        }, ensure_ascii=False)


class TextAnalyzer:
    """Быстрый фильтр галлюцинаций и подготовка контекста для LLM."""

    def __init__(self, language: str = "ru", min_confidence: float = -1.0):
        self.language = language
        self.min_confidence = min_confidence

    def analyze(self, transcription: TranscriptionResult) -> AnalysisResult:
        raw_text = (transcription.text or "").strip()
        cleaned = re.sub(r"\s+", " ", raw_text)
        confidence = getattr(transcription, "confidence", 0.0)

        # Проверяем, не является ли фраза известной галлюцинацией Whisper или шумом
        is_valid = self._validate_text(cleaned, confidence)
        is_question = cleaned.endswith("?")
        word_count = len(cleaned.split()) if cleaned else 0

        return AnalysisResult(
            text=cleaned,
            is_valid=is_valid,
            is_question=is_question,
            word_count=word_count,
            confidence=confidence,
        )

    def create_message(self, analysis: AnalysisResult) -> AudioMessage:
        """Создать сообщение для передачи в процесс LLM."""
        return AudioMessage(
            type=MessageType.ANALYSIS,
            data=analysis.to_json(),
            metadata={
                "text": analysis.text,
                "is_valid": analysis.is_valid,
                "is_question": analysis.is_question,
                "confidence": analysis.confidence,
            }
        )

    def _validate_text(self, text: str, confidence: float) -> bool:
        """Отсеивает пустоту, низкую уверенность и фантомные субтитры."""
        if not text:
            return False

        # Убираем пунктуацию для проверки на фантомные фразы
        normalized = re.sub(r"[^\w\s]", "", text.lower()).strip()
        if not normalized or normalized in HALLUCINATION_PHRASES:
            return False

        # Если Whisper совсем не уверен в распознавании (обычно шум/вздох)
        if confidence < self.min_confidence:
            return False

        return True
