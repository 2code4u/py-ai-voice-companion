# TTSWhisper

Сервис голосового анализа: захват аудио с микрофона, транскрипция через Whisper и подготовка данных для LLM-ассистента.

## Установка

```bash
# Активировать виртуальное окружение
.venv\Scripts\activate

# Установить зависимости
pip install -r requirements.txt
```

## Запуск

### Полный пайплайн (оба процесса)

```bash
python run_all.py
```

Запускает два процесса:
- **Процесс A (Engine)** — захват аудио → Whisper → анализ
- **Процесс B (Subscriber)** — читает результаты из Queue

Говоришь в микрофон → получаешь текст + анализ + LLM-контекст.

### Только Engine (отладка)

```bash
python run_tts.py
```

Запускает только захват и транскрипцию. Выводит метрики в консоль.

### Только Subscriber

```bash
python neighbor_example.py
```

Подключается к Queue и выводит результаты. Используется для интеграции в другое приложение.

## Архитектура

```
Процесс A (Engine)
├── AudioRecorder    → захват с микрофона, VAD-очередь фраз
├── WhisperWorker    → транскрипция (faster-whisper + Silero VAD)
├── TextAnalyzer     → фильтр галлюцинаций + валидация
└── TTSWhisperEngine → оркестрация пайплайна
         │
    multiprocessing.Queue
    ├─ RAW_AUDIO   → сырые байты аудио
    ├─ STT_TEXT    → транскрибированный текст + метаданные
    ├─ ANALYSIS    → JSON с метриками для LLM
    └─ SPEECH_STARTED → сигнал начала речи (для прерывания TTS)
         │
Процесс B (Subscriber)
└── Читает из Queue, обрабатывает по типу
```

## Настройка

Переменные окружения (`.env`):

```env
# VAD (Voice Activity Detection)
VAD_SILENCE_THRESHOLD=0.030   # Порог RMS для начала речи
VAD_SILENCE_LIMIT=1.8         # Время тишины для окончания фразы (сек)
VAD_CHUNK_DURATION=0.1        # Размер чанка для проверки громкости (сек)

# Whisper
WHISPER_INITIAL_PROMPT="Чач"  # Подсказка для имен и сленга
```

### Подбор порога шума

Используй утилиту `utils/noise_check.py` для автоматического подбора `VAD_SILENCE_THRESHOLD`:

```bash
python utils/noise_check.py
```

Скрипт измерит фоновый шум и рекомендованный порог.

## Структура

```
TTSWhisper/
├── tts_whisper/           # Основной пакет
│   ├── __init__.py        # Экспорты
│   ├── message.py         # Модели сообщений (AudioMessage, MessageType)
│   ├── recorder.py        # Захват аудио (VAD-очередь фраз)
│   ├── whisper_worker.py  # Транскрипция (faster-whisper)
│   ├── analyzer.py        # Фильтр галлюцинаций + валидация
│   └── engine.py          # TTSWhisperEngine
├── run_tts.py                # Процесс A (Engine + отладка)
├── neighbor_example.py    # Процесс B (Subscriber)
├── run_all.py             # Запуск обоих процессов
├── utils/
│   └── noise_check.py     # Утилита подбора порога шума
├── .env
└── models/                # Модели Whisper
```

## Типы сообщений

| Тип | Данные | Описание |
|-----|--------|----------|
| `RAW_AUDIO` | `bytes` | Сырые PCM данные аудио |
| `STT_TEXT` | `str` | Транскрибированный текст |
| `ANALYSIS` | `str` (JSON) | Метрики для LLM (confidence, is_question, word_count) |
| `SPEECH_STARTED` | `str` | Сигнал начала речи (для прерывания TTS) |

## Фильтр галлюцинаций

`TextAnalyzer` отсеивает фантомные фразы Whisper (например, "продолжение следует", "спасибо за просмотр") и проверяет уверенность распознавания. Если текст не прошёл валидацию — он не попадает в очередь.

## Пример интеграции

```python
import multiprocessing as mp
from tts_whisper import TTSWhisperEngine

queue = mp.Queue()

# Подключаем к своему приложению
engine = TTSWhisperEngine(output_queue=queue)
engine.start()

# Читаем результаты
while True:
    msg = queue.get()
    if msg.type.value == "stt_text":
        print(f"Текст: {msg.data}")
    elif msg.type.value == "analysis":
        print(f"Анализ: {msg.data}")
```
