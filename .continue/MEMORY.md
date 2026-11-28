# AI Втубер — Архитектура Проекта

## Обзор

Модульная система с Orchestrator в центре. Каждый подсистемный модуль определён через абстрактный базовый класс (`Base*`), что позволяет заменять любую компоненту без изменения ядра.

```
main.py
  ├── load_config() — читает .env → конфигурационный словарь
  ├── create_orchestrator() — собирает модули по абстракциям
  └── Orchestrator.start() — главный цикл
       ├── ChatReader (Twitch / YouTube / Console)
       ├── Brain (LLM: Qwen3.6-35B-A3B)
       ├── TTS (Gradio + RVC: ru-RU-SvetlanaNeural)
       ├── Avatar (VTube Studio API)
       └── STT (WhisperSTT → subprocess → stdout IPC)
            └── Process: stt_bridge.py
                 └── TTSWhisperEngine (mic → VAD → Whisper → TextAnalyzer)
```

## Потоки Данных

### 1. Chat → Response (основной поток)
```
ChatReader → Orchestrator._process_message() → Brain.generate_response()
  → Avatar.set_emotion() → TTS.speak() → Avatar lip-sync (thread)
```

### 2. Microphone → Response (STT subprocess)
```
Mic → AudioRecorder (VAD phrase detection) → WhisperWorker (faster-whisper)
  → TextAnalyzer (hallucination filter) → stdout IPC (@@IPC@@ JSON)
  → WhisperSTT._read_stdout_loop() → _ready_texts queue
  → Orchestrator._stt_listen_loop() → _process_message("Creator", text)
```

### 3. TTSWhisper Engine (внутри subprocess)
```
Mic → AudioRecorder.get_last_phrase() → whisper.transcribe(vad_filter=True)
  → TextAnalyzer.analyze() → AudioMessage(STT_TEXT / RAW_AUDIO / ANALYSIS)
```

## Ключевые Компоненты

### Orchestrator (`connector/orchestrator.py`)
- **Роль:** Центральный контроллер потока: Chat/STT → Brain → TTS → Avatar
- **Поток:** Single-threaded основной цикл + фоновый STT thread
- **Методы:**
  - `start()` — запускает все модули, входит в главный цикл
  - `_process_message(username, text)` — обработка одного сообщения (LLM → TTS → Avatar)
  - `_start_stt_thread()` — запускает subprocess STT + фоновый поток чтения
  - `_stt_listen_loop()` — читает готовый текст из STT queue
  - `stop()` — безопасная остановка всех модулей
- **Lip-sync:** `_simulate_lip_sync()` — отдельный daemon-thread, пульсирует mouth_open во время речи

### ChatReader (`connector/chat_reader.py`)
- **ChatSource** (base class): `start(callback)`, `stop()`, `_run(callback)`
- **TwitchChat:** IRC-протокол (`irc.client.Reactor`), канал → Twitch OAuth
- **YouTubeChat:** `youtube_live_chat.get_live_chat()`, video_id
- **ConsoleChat:** `input()` для ручного тестирования
- **ChatReader:** Централизованный менеджер, `add_source()`, `get_next_message(timeout)`

### Brain / LLM (`brain/`)
| Файл | Роль |
|------|------|
| `base_llm.py` | `BaseLLM` — абстракция: `generate_response()`, `get_emotion_map()` |
| `openai_llm.py` | `OpenAILLM` — OpenAI-compatible API (HuggingFace, Groq, Ollama) |
| `stub_llm.py` | `StubLLM` — рандомные цундере-фразы для тестов |
| `system_prompt.py` | Личность Еулы-Сан + EMOTION_TAGS карта |
| `memory.py` | `DialogueMemory` — sliding window (max 20 сообщений), system prompt на индексе 0 |

**Emotion Tags:** `[радость]`, `[злость]`, `[грусть]`, `[удивление]`, `[бессилие]`, `[спокойствие]`

### TTS (`tts/`)
| Файл | Роль |
|------|------|
| `base_tts.py` | `BaseTTS` — абстракция: `synthesize()`, `play_audio()`, `speak()` |
| `gradio_tts.py` | `GradioTTS` — Gradio Client + RVC голосовая конвертация |
| `gradio_tts_config.yaml` | RVC параметры: pitch, index_rate, f0_method, voice model path |

**GradioTTS:** `synthesize()` → вызов `/enforce_terms_1` API → WAV файл → `play_audio()` → `sounddevice` → виртуальный микрофон

### STT (`stt/`)
| Файл | Роль |
|------|------|
| `base_stt.py` | `BaseSTT` — абстракция: `recognize()`, `listen_once()` |
| `whisper_stt.py` | `WhisperSTT` — subprocess с отдельным venv, stdout IPC |

**WhisperSTT:** Запускает `stt_bridge.py` в subprocess → парсит `@@IPC@@{...}` stdout → `mp.Event(is_bot_speaking)` для прерывания STT во время речи бота

### Avatar (`avatar/`)
| Файл | Роль |
|------|------|
| `base_avatar.py` | `BaseAvatar` — абстракция: `connect()`, `set_emotion()`, `set_mouth_open()` |
| `vtube_avatar.py` | `VTubeAvatar` — VTube Studio HTTP API (localhost:8080) |

**VTubeAvatar:** `connect()` → `get_current_model` → `get_model_parts` (mouth/eye detection) → `set_param_float()` для эмоций и липсинка

### TTSWhisper Sub-Module (`mainModules/TTSWhisper/`)
Отдельный процесс с собственным `.venv` и `.env`.

| Файл | Роль |
|------|------|
| `stt_bridge.py` | Точка входа subprocess: создаёт `TTSWhisperEngine`, читает queue → stdout IPC |
| `tts_whisper/engine.py` | `TTSWhisperEngine` — объединяет Recorder + Whisper + Analyzer |
| `tts_whisper/recorder.py` | `AudioRecorder` — mic capture через `sounddevice`, VAD phrase detection |
| `tts_whisper/whisper_worker.py` | `WhisperWorker` — `faster-whisper`, Silero VAD, транскрипция |
| `tts_whisper/analyzer.py` | `TextAnalyzer` — hallucination filter + confidence validation |
| `tts_whisper/message.py` | `AudioMessage` / `MessageType` — IPC data structures |
| `utils/noise_check.py` | Утилита для авто-настройки VAD silence threshold |

**MessageType Enum:**
- `RAW_AUDIO` — бинарные данные аудио
- `STT_TEXT` — транскрибированный текст
- `ANALYSIS` — результат анализа для LLM
- `STATUS` — статус процесса
- `SPEECH_STARTED` — сигнал начала речи (для прерывания TTS)

## Режимы Работы (`--mode`)

| Режим | Chat | STT | TTS | Avatar |
|-------|------|-----|-----|--------|
| `console` | ConsoleChat (ручной) | ❌ | ✅ | ✅ |
| `full` | ConsoleChat | ✅ | ✅ | ✅ |
| `twitch` | TwitchChat | ✅ | ✅ | ✅ |
| `youtube` | YouTubeChat | ✅ | ✅ | ✅ |

## Конфигурация (.env)

| Переменная | По умолчанию | Роль |
|------------|-------------|------|
| `LLM_API_KEY` | `sk-no-key-required` | API ключ LLM |
| `LLM_BASE_URL` | `http://127.0.0` | URL LLM API |
| `LLM_MODEL_NAME` | `Qwen3.6-35B-A3B` | Имя модели |
| `GRADIO_URL` | `http://127.0.0.1:7860` | Gradio TTS сервер |
| `VIRTUAL_MIC` | `CABLE Input` | Виртуальный микрофон |
| `TTS_VOICE` | `ru-RU-SvetlanaNeural` | Голос TTS |
| `VTUBE_PLUGIN_ID` | `` | ID плагина VTube Studio |
| `VTUBE_API_KEY` | `` | API ключ VTube Studio |
| `TWITCH_OAUTH_TOKEN` | `` | OAuth Twitch |
| `TWITCH_USERNAME` | `` | Имя Twitch |
| `STT_MODEL_SIZE` | `large-v3-turbo` | Размер Whisper модели |
| `STT_DEVICE` | `cuda` | Устройство STT |
| `STT_COMPUTE_TYPE` | `int8_float16` | Тип вычислений |
| `VAD_CHUNK_DURATION` | `0.1` | Длительность чанка VAD (с) |
| `VAD_SILENCE_THRESHOLD` | `0.015` | Порог тишины VAD |
| `VAD_SILENCE_LIMIT` | `1.5` | Лимит тишины VAD (с) |
| `WHISPER_INITIAL_PROMPT` | Приветствие | Начальный промпт Whisper |
| `STT_PYTHON_EXE` | `` | Путь к python.exe STT venv |
| `STT_BRIDGE_SCRIPT` | `` | Путь к stt_bridge.py |
| `CREATOR_NAME` | `Creator` | Имя создателя |

## Архитектурные Паттерны

1. **Dependency Injection через ABC:** Каждый модуль — `Base*` + конкретная реализация. `Orchestrator` работает только с абстракциями.
2. **Process Isolation для STT:** Whisper работает в отдельном процессе с собственным venv, IPC через stdout `@@IPC@@` JSON.
3. **Emotion Tag System:** LLM возвращает `(text, emotion_tag)`, парсится в VTube Studio параметры.
4. **Sliding Window Memory:** `DialogueMemory` — max 20 сообщений, системный промпт на индексе 0.
5. **Parallel Lip-sync:** `_simulate_lip_sync()` в отдельном daemon-thread, синхронизируется через `threading.Event`.
6. **Bot Speaking Guard:** `is_bot_speaking` (mp.Event) — STT игнорирует собственный голос бота.

## Текущий Статус Разработки

### Завершено:
- ✅ Базовая архитектура с Orchestrator и Base* абстракциями
- ✅ ChatReader: Twitch (IRC), YouTube, Console
- ✅ Brain: BaseLLM, StubLLM, DialogueMemory, System Prompt, Emotion Tags
- ✅ TTS: BaseTTS, GradioTTS (RVC), config.yaml
- ✅ STT: BaseSTT, WhisperSTT (subprocess + stdout IPC)
- ✅ Avatar: BaseAvatar, VTubeAvatar (HTTP API)
- ✅ TTSWhisper sub-module: Engine, Recorder, WhisperWorker, TextAnalyzer, IPC messages
- ✅ main.py: CLI args, config loading, orchestrator factory
- ✅ Тесты: local_emulation, local_test_tts, local_analysis

### В Процессе:
- 🔧 `OpenAILLM` определён но закомментирован в main.py (используется StubLLM)
- 🔧 Интеграция TTSWhisper Engine через mp.Queue в main Orchestrator (текущий STT — через subprocess IPC)

### Следующие Шаги:
1. Раскомментировать/подключить `OpenAILLM` вместо `StubLLM`
2. Добавить чтение `mp.Queue` от TTSWhisper Engine напрямую (вместо subprocess IPC)
3. Обработка `SPEECH_STARTED` для прерывания TTS при голосе создателя
4. Добавить Discord ChatSource

## Запущенные Процессы

| Процесс | Описание |
|---------|----------|
| Основной | Orchestrator + ChatReader + LLM + TTS + Avatar |
| STT Subprocess | `stt_bridge.py` → `TTSWhisperEngine` (mic → Whisper → stdout IPC) |
| Gradio TTS Server | Отдельный процесс на порту 7860/6969 |
