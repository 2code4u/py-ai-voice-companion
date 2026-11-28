"""
Реализация TTS через Gradio + RVC.

Замена: создайте класс, наследующийся от BaseTTS, и замените ядро в Orchestrator.
"""

import sounddevice as sd
import soundfile as sf
from pathlib import Path
from gradio_client import Client
import yaml
import re
import time

from tts.base_tts import BaseTTS

_CONFIG_PATH = Path(__file__).parent / "gradio_tts_config.yaml"
with open(_CONFIG_PATH, "r", encoding="utf-8") as _f:
    _CFG = yaml.safe_load(_f)


_EMOJI_RE = re.compile(
    "["
    "\U0001F600-\U0001F64F"
    "\U0001F300-\U0001F5FF"
    "\U0001F680-\U0001F6FF"
    "\U0001F1E0-\U0001F1FF"
    "\U00002702-\U000027B0"
    "\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "]+",
    flags=re.UNICODE,
)
_ACTION_RE = re.compile(r"\*[^*]+\*")


def _prepare_for_tts(text: str) -> str:
    """Убирает эмодзи и действия в звёздочках перед синтезом речи."""
    text = _EMOJI_RE.sub("", text)
    text = _ACTION_RE.sub("", text)
    return " ".join(text.split()).strip()

class GradioTTS(BaseTTS):
    """TTS-модуль на базе Gradio + RVC."""

    PREDICT_ORDER = _CFG["predict_order"]
    DEFAULTS = _CFG["defaults"]

    def __init__(self, gradio_url: str = "http://127.0.0.1:6969",
                 virtual_mic: str = "CABLE Input",
                 voice: str = "ru-RU-SvetlanaNeural",
                 **tts_kwargs):
        self.gradio_url = gradio_url
        self.virtual_mic = virtual_mic
        self.voice = voice
        self.tts_kwargs = tts_kwargs
        self.client = Client(gradio_url)
        self._device_id = self._find_device()

    def _find_device(self) -> int | None:
        if not self.virtual_mic:
            return None
        devices = sd.query_devices()
        for i, dev in enumerate(devices):
            if self.virtual_mic.lower() in dev.get("name", "").lower():
                return i
        return None

    def device_info(self):
        """Возвращает инфо о найденном устройстве."""
        if self._device_id is not None:
            devices = sd.query_devices()
            name = devices[self._device_id].get("name", "unknown")
            return f"device_id={self._device_id}, name={name}"
        return "device_id=None (не найдено)"

    def synthesize(self, text: str) -> str:
        clean_text = _prepare_for_tts(text)
        if not clean_text:
            return ""

        params = {**self.DEFAULTS, "tts_text": clean_text}
        params.update(self.tts_kwargs)

        args = [params[key] for key in self.PREDICT_ORDER]
        result = self.client.predict(*args, api_name="/enforce_terms_1")
        audio_path = result[1] if isinstance(result, (list, tuple)) else result
        
        if not audio_path:
            return ""
        return audio_path

    def play_audio(self, audio_path: str, toMe: bool = False):
        """Воспроизводит аудиофайл через виртуальный микрофон."""
        data, samplerate = sf.read(audio_path)
        device_kwargs = {"device": self._device_id} if self._device_id is not None else {}
        if toMe:
            sd.play(data, samplerate)
        else:
            sd.play(data, samplerate, **device_kwargs)
        sd.wait()

    def speak(self, text: str, toMe: bool = False) -> None:
        t0 = time.perf_counter()
        audio_path = self.synthesize(text)
        t_synth = time.perf_counter()
        print(f"[TIMING] Gradio+RVC синтез: {t_synth - t0:.2f} сек")

        if audio_path:
            self.play_audio(audio_path, toMe=toMe)