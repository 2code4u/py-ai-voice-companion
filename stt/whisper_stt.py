import json
import multiprocessing as mp
import os
import queue
import subprocess
import threading
from typing import Optional

from stt.base_stt import BaseSTT


class WhisperSTT(BaseSTT):
    """Запускает STT-модуль в его собственном venv через subprocess."""

    def __init__(
        self,
        stt_python_exe: str,  # Путь к python.exe внутри venv модуля STT
        stt_script_path: str, # Путь к stt_bridge.py
        env_overrides: dict[str, str] | None = None,
    ):
        self.stt_python_exe = stt_python_exe
        self.stt_script_path = stt_script_path
        self.env_overrides = env_overrides or {}

        self._proc: Optional[subprocess.Popen] = None
        self._running = False
        self._ready_texts: queue.Queue[str] = queue.Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self.is_bot_speaking = mp.Event()

    def start(self) -> None:
        if self._running:
            return

        if not os.path.exists(self.stt_python_exe):
            raise FileNotFoundError(f"Не найден Python для STT: {self.stt_python_exe}")

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env.update(self.env_overrides)

        self._proc = subprocess.Popen(
            [self.stt_python_exe, "-u", self.stt_script_path],
            cwd=os.path.dirname(self.stt_script_path),  # Рабочая папка модуля STT
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        self._running = True

        self._reader_thread = threading.Thread(
            target=self._read_stdout_loop,
            daemon=True,
            name="STTSubprocessReader",
        )
        self._reader_thread.start()
        print(f"[WhisperSTT] Запущен изолированный процесс (PID={self._proc.pid})")

    def _read_stdout_loop(self) -> None:
        assert self._proc and self._proc.stdout
        for line in self._proc.stdout:
            if not self._running:
                break
            line = line.strip()
            if line.startswith("@@IPC@@"):
                if self.is_bot_speaking.is_set():
                    continue
                try:
                    data = json.loads(line[7:])
                    if data.get("type") == "stt_text" and data.get("text"):
                        self._ready_texts.put(data["text"])
                except json.JSONDecodeError:
                    pass
            elif line:
                # Обычные логи из STT (загрузка модели, микрофон) пробрасываем в консоль
                print(f"[STT-Log] {line}")

    def listen_once(self, duration: float = 0.5) -> Optional[str]:
        if not self._running:
            self.start()
        try:
            return self._ready_texts.get(timeout=duration)
        except queue.Empty:
            return None

    def stop(self) -> None:
        self._running = False
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        print("[WhisperSTT] Изолированный процесс остановлен")

    def recognize(self, audio_data: Optional[bytes] = None) -> str:
        res = self.listen_once(duration=30.0)
        return res if res else ""
