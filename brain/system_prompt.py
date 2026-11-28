"""
Системный промпт, определяющий личность, характер и правила поведения аватара.
"""
from personality import PERSON

SYSTEM_PROMPT = (
    PERSON +
    """
    """
)

# Карта тегов эмоций к триггерам VTube Studio
EMOTION_TAGS = {
    "радость": "happy",
    "злость": "angry",
    "грусть": "sad",
    "удивление": "surprised",
    "бессилие": "exhausted",
    "спокойствие": "neutral",
    "взволнованный": "flustered",
    "самодовольный": "smug",
    "воодушевление.": "excited",
}
