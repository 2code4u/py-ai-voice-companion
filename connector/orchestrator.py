"""
Оркестратор — связующее звено всех модулей.
Управляет основным циклом общения: чтение чата / голоса → LLM → TTS → Avatar.
"""

import random
import threading
import time
from typing import Optional
import os
from dotenv import load_dotenv

from avatar.base_avatar import BaseAvatar
from brain.base_llm import BaseLLM
from connector.chat_reader import ChatReader
from stt.base_stt import BaseSTT
from tts.base_tts import BaseTTS


class Orchestrator:
    """Центральный контроллер, объединяющий все модули аватара."""

    def __init__(
        self,
        brain: BaseLLM,
        tts: BaseTTS,
        avatar: BaseAvatar | None,
        chat_reader: ChatReader,
        stt: BaseSTT | None = None,
        creator_name: str = "Дио",
    ):
        self.brain = brain
        self.tts = tts
        self.avatar = avatar
        self.chat_reader = chat_reader
        self.stt = stt
        self.creator_name = creator_name

        self._running = False
        self._lock = threading.Lock()
        self._stt_thread: Optional[threading.Thread] = None

    load_dotenv()  # загружает переменные из .env файла

    def start(self) -> None:
        """Запускает аватар и все подключённые модули."""
        self._running = True

        if self.avatar:
            connected = self.avatar.connect()
            if not connected:
                print("[Orchestrator] Avatar не подключён, некоторые функции будут недоступны")
                self.avatar = None
            else:
                print("[Orchestrator] Аватар запущен. Ожидание сообщений...")
        if self.stt:
            self._start_stt_thread()

        # Если нет chat_reader — используем ручной ввод
        manual_input = self.chat_reader is None
        if manual_input:
            print("[Orchestrator] Ручной режим. Вводи сообщение (или 'quit' для выхода):")

        try:
            if manual_input:
                try:
                    while self._running:
                        line = input()
                        if line.lower() in ("quit", "exit", "выход"):
                            break
                        if line.strip():
                            self._process_message("manual", line.strip())
                except EOFError:
                    pass
            else:
                if hasattr(self.chat_reader, "start"):
                    self.chat_reader.start()
                while self._running:
                    msg = self.chat_reader.get_next_message(timeout=0.5)
                    if msg:
                        username, text = msg
                        self._process_message(username, text)
        except KeyboardInterrupt:
            print("\n[Orchestrator] Получен сигнал остановки...")
        finally:
            self.stop()

    def _start_stt_thread(self) -> None:
        """Запускает процесс STT и фоновый поток чтения очереди."""
        if not self.stt:
            return

        self.stt.start()
        self._stt_thread = threading.Thread(
            target=self._stt_listen_loop,
            daemon=True,
            name="STTListenLoop",
        )
        self._stt_thread.start()
        print("[Orchestrator] STT модуль запущен в фоновом потоке")

    def _stt_listen_loop(self) -> None:
        """Фоновый цикл: забирает готовый текст из очереди процесса STT."""
        print("[Orchestrator] Ожидание речи с микрофона...")

        while self._running:
            try:
                text = self.stt.listen_once(duration=0.5)
                if text and text.strip():
                    self._process_message(self.creator_name, text)
                else:
                    time.sleep(0.02)
            except Exception as e:
                print(f"[Orchestrator] Ошибка STT: {e}")
                time.sleep(0.5)

    def stop(self) -> None:
        """Безопасно останавливает все модули и потоки."""
        if not self._running:
            return

        self._running = False

        if self.stt:
            self.stt.stop()

        if self._stt_thread and self._stt_thread.is_alive():
            self._stt_thread.join(timeout=2.0)

        if self.chat_reader:
            self.chat_reader.stop()
        print("[Orchestrator] Аватар остановлен.")

    def _process_message(self, username: str, text: str) -> None:
        """Обработка одного сообщения: LLM → TTS → Avatar."""
        with self._lock:
            t_start = time.perf_counter()

            print(f"\n[{username}]: {text}")

            # 1. Генерация ответа LLM
            try:
                # Если это создатель — передаём его имя, иначе — имя зрителя
                response_text, emotion_tag = self.brain.generate_response(text, author=username)
            except Exception as e:
                print(f"[Orchestrator] Ошибка LLM: {e}")
                return
            
            t_llm = time.perf_counter()
            print(f"[TIMING] LLM ответила за: {t_llm - t_start:.2f} сек")

            if not response_text or not response_text.strip():
                return

            print(f"[{os.environ['HER_NAME']}]: {response_text}")

            # 2. Установка эмоции на аватаре
            if emotion_tag and self.avatar and self.avatar.is_connected:
                emotion_map = self.brain.get_emotion_map()
                avatar_emotion = emotion_map.get(emotion_tag)
                if avatar_emotion is not None:
                    try:
                        self.avatar.set_emotion(avatar_emotion)
                    except Exception as e:
                        print(f"[Orchestrator] Ошибка Avatar (эмоция): {e}")

            # 3. Озвучка + параллельный липсинк (не удваиваем время ожидания)
            if self.stt and hasattr(self.stt, "is_bot_speaking"):
                self.stt.is_bot_speaking.set()

        speaking_done = threading.Event()
        lip_thread = None

        try:
            if self.avatar and self.avatar.is_connected:
                lip_thread = threading.Thread(
                    target=self._simulate_lip_sync,
                    args=(speaking_done,),
                    daemon=True,
                )
                lip_thread.start()

            if self.tts:
                self.tts.speak(response_text, toMe=True)

                t_tts_end = time.perf_counter()
                print(f"[TIMING] TTS (синтез + проигрывание): {t_tts_end - t_llm:.2f} сек")
        finally:
            speaking_done.set()
            # if lip_thread:
            #     lip_thread.join(timeout=0.5)
            if self.stt and hasattr(self.stt, "is_bot_speaking"):
                time.sleep(0.2)
                self.stt.is_bot_speaking.clear()

    def _simulate_lip_sync(self, speaking_done: threading.Event) -> None:
        if not self.avatar or not self.avatar.is_connected:
            return
        try:
            while not speaking_done.is_set() and self._running:
                self.avatar.set_mouth_open(random.uniform(0.3, 1.0), transition_ms=50)
                time.sleep(0.05)
            self.avatar.set_mouth_open(0.0, transition_ms=200)
        except Exception as e:
            print(f"[Orchestrator] Ошибка Avatar (lip_sync): {e}")

    def process_manual_input(self, text: str) -> None:
        """Обработка ручного ввода (для тестирования)."""
        self._process_message("manual", text)
