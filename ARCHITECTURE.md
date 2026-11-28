# ARCHITECTURE.md

> Сгенерировано автоматически через `arch_reviewer.py --generate-arch-doc`
> Дата генерации: 2026-11-27 07:59

## Структура проекта

```
├── avatar/
│   ├── __init__.py
│   ├── base_avatar.py
│   ├── vtube_avatar.py
├── brain/
│   ├── __init__.py
│   ├── base_llm.py
│   ├── memory.py
│   ├── openai_llm.py
│   ├── stub_llm.py
│   ├── system_prompt.py
├── connector/
│   ├── __init__.py
│   ├── chat_reader.py
│   ├── orchestrator.py
├── mainModules/
│   ├── TTSWhisper/
│   │   ├── tts_whisper/
│   │   │   ├── __init__.py
│   │   │   ├── analyzer.py
│   │   │   ├── engine.py
│   │   │   ├── message.py
│   │   │   ├── recorder.py
│   │   │   ├── whisper_worker.py
│   │   ├── utils/
│   │   │   ├── noise_check.py
│   │   ├── neighbor_example.py
│   │   ├── README.md
│   │   ├── run_all.py
│   │   ├── run_tts.py
│   │   ├── stt_bridge.py
├── stt/
│   ├── __init__.py
│   ├── base_stt.py
│   ├── whisper_stt.py
├── tools/
│   ├── base_tool.py
│   ├── memory_tools.py
│   ├── registry.py
├── tts/
│   ├── __init__.py
│   ├── base_tts.py
│   ├── gradio_tts.py
│   ├── gradio_tts_config.yaml
├── utils/
├── main.py
├── personality.py
├── plans.txt
├── requirements.txt
```

## Модули и API

**avatar\__init__.py**


**avatar\base_avatar.py**

- `class BaseAvatar`: `__init__()`, `connect()`, `is_connected()`, `set_emotion()`, `set_mouth_open()`, `trigger_animation()`

**avatar\vtube_avatar.py**

- `class VTubeAvatar`: `__init__()`, `_request()`, `connect()`, `_load_model_parts()`, `set_emotion()`, `set_mouth_open()`, `trigger_animation()`

**brain\__init__.py**


**brain\base_llm.py**

- `class BaseLLM`: `__init__()`, `generate_response()`, `get_emotion_map()`, `emotion_map()`

**brain\memory.py**

- `class DialogueMemory`: `__init__()`, `add_user_message()`, `add_assistant_message()`, `get_messages()`, `_trim()`, `get_raw_history()`, `message_count()`

**brain\openai_llm.py**

- `class OpenAILLM`: `__init__()`, `generate_response()`, `get_emotion_map()`, `_extract_emotion()`, `_clean_for_tts()`

**brain\stub_llm.py**

- `class StubLLM`: `__init__()`, `generate_response()`, `get_emotion_map()`, `_extract_emotion()`, `_clean_emotion_tag()`

**brain\system_prompt.py**


**connector\__init__.py**


**connector\chat_reader.py**

- `class ChatSource`: `__init__()`, `start()`, `stop()`, `_run()`
- `class TwitchChat`: `__init__()`, `_run()`
- `class YouTubeChat`: `__init__()`, `_run()`
- `class ConsoleChat`: `__init__()`, `_run()`
- `class ChatReader`: `__init__()`, `add_source()`, `start()`, `stop()`, `get_next_message()`

**connector\orchestrator.py**

- `class Orchestrator`: `__init__()`, `start()`, `_start_stt_thread()`, `_stt_listen_loop()`, `stop()`, `_process_message()`, `_simulate_lip_sync()`, `process_manual_input()`

**main.py**

- `parse_args()`
- `load_config()`
- `_create_shared_modules()`
- `create_orchestrator()`
- `main()`

**mainModules\TTSWhisper\neighbor_example.py**

- `run_subscriber()`
- `_handle_raw_audio()`
- `_handle_stt_text()`
- `_handle_analysis()`
- `main()`

**mainModules\TTSWhisper\run_all.py**

- `main()`

**mainModules\TTSWhisper\run_tts.py**

- `_debug_queue_consumer()`
- `run_engine()`
- `main()`

**mainModules\TTSWhisper\stt_bridge.py**

- `main()`

**mainModules\TTSWhisper\tts_whisper\__init__.py**


**mainModules\TTSWhisper\tts_whisper\analyzer.py**

- `class AnalysisResult`: `to_json()`
- `class TextAnalyzer`: `__init__()`, `analyze()`, `create_message()`, `_validate_text()`

**mainModules\TTSWhisper\tts_whisper\engine.py**

- `_vad_param()`
- `class TTSWhisperEngine`: `__init__()`, `is_running()`, `start()`, `stop()`, `send_message()`, `_run_loop()`, `_process_phrase()`

**mainModules\TTSWhisper\tts_whisper\message.py**

- `class MessageType`
- `class AudioMessage`: `to_dict()`, `__repr__()`

**mainModules\TTSWhisper\tts_whisper\recorder.py**

- `class AudioRecorder`: `__init__()`, `is_running()`, `device_name()`, `start()`, `stop()`, `get_last_phrase()`, `get_last_phrase_raw()`, `_audio_callback()`

**mainModules\TTSWhisper\tts_whisper\whisper_worker.py**

- `class TranscriptionResult`: `is_empty()`
- `class WhisperWorker`: `__init__()`, `is_initialized()`, `initialize()`, `transcribe()`, `shutdown()`

**mainModules\TTSWhisper\utils\noise_check.py**


**personality.py**


**stt\__init__.py**


**stt\base_stt.py**

- `class BaseSTT`: `recognize()`, `listen_once()`

**stt\whisper_stt.py**

- `class WhisperSTT`: `__init__()`, `start()`, `_read_stdout_loop()`, `listen_once()`, `stop()`, `recognize()`

**tools\base_tool.py**

- `class BaseTool`: `to_openai_schema()`, `execute()`

**tools\memory_tools.py**

- `class GetRecentMemoryTool`: `__init__()`, `execute()`

**tools\registry.py**

- `class ToolRegistry`: `__init__()`, `register()`, `get_schemas()`, `execute()`

**tts\__init__.py**


**tts\base_tts.py**

- `class BaseTTS`: `synthesize()`, `play_audio()`, `speak()`

**tts\gradio_tts.py**

- `_prepare_for_tts()`
- `class GradioTTS`: `__init__()`, `_find_device()`, `device_info()`, `synthesize()`, `play_audio()`, `speak()`
