"""
Модуль чтения чата — читает сообщения из различных источников.
Поддерживает:
  1. Twitch чат (via irc)
  2. YouTube live чат (via youtube-live-chat-parser)
  3. Discord (via discord.py)
  4. Ручной ввод из консоли
"""

import threading
import time
from typing import Callable, Optional
from queue import Queue, Empty


class ChatSource:
    """Базовый класс для источников чата."""

    def __init__(self, name: str):
        self.name = name
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self, callback: Callable[[str, str], None]):
        """Запускает чтение чата. callback(username, message)"""
        self._running = True
        self._thread = threading.Thread(target=self._run, args=(callback,), daemon=True)
        self._thread.start()

    def stop(self):
        """Останавливает чтение чата."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self, callback: Callable[[str, str], None]):
        raise NotImplementedError


class TwitchChat(ChatSource):
    """Чтение чата Twitch."""

    def __init__(self, channel: str, username: str, oauth_token: str):
        super().__init__("twitch")
        self.channel = channel.lower()
        self.username = username
        self.oauth_token = oauth_token

    def _run(self, callback: Callable[[str, str], None]):
        try:
            import irc.client
        except ImportError:
            print("[Chat] Установите 'irc' для чтения Twitch: pip install irc")
            return

        server = irc.client.Reactor()
        connection = server.nick(self.username)
        connection.connect("irc.chat.twitch.tv", 6667, f"{self.username}:{self.oauth_token}")

        def on_privmsg(client, event):
            if "PRIVMSG" in event.type:
                nick = event.source.split("!")[0]
                msg = event.arguments[0]
                callback(nick, msg)

        server.events.add_handler("privmsg", on_privmsg)

        while self._running:
            time.sleep(0.1)

        connection.disconnect()


class YouTubeChat(ChatSource):
    """Чтение чата YouTube Live."""

    def __init__(self, video_id: str):
        super().__init__("youtube")
        self.video_id = video_id

    def _run(self, callback: Callable[[str, str], None]):
        try:
            from youtube_live_chat import get_live_chat
        except ImportError:
            print("[Chat] Установите 'youtube-live-chat-parser': pip install youtube-live-chat-parser")
            return

        chat = get_live_chat(self.video_id)

        while self._running:
            try:
                comment = chat.next()
                if hasattr(comment, 'author') and hasattr(comment, 'text'):
                    callback(comment.author, comment.text)
            except Exception as e:
                print(f"[Chat] YouTube чат ошибка: {e}")
                time.sleep(2)


class ConsoleChat(ChatSource):
    """Ручной ввод чата из консоли (для тестирования)."""

    def __init__(self, name: str = "console"):
        super().__init__(name)

    def _run(self, callback: Callable[[str, str], None]):
        print("[Chat] Консольный режим. Введите сообщение (или 'quit' для выхода):")
        while self._running:
            try:
                line = input()
                if line.lower() in ("quit", "exit", "выход"):
                    self._running = False
                    break
                if line.strip():
                    callback("viewer", line.strip())
            except EOFError:
                break


class ChatReader:
    """Централизованный менеджер источников чата."""

    def __init__(self):
        self._sources: list[ChatSource] = []
        self._message_queue = Queue()
        self._listener_thread = None

    def add_source(self, source: ChatSource):
        """Добавляет источник чата."""
        self._sources.append(source)

    def start(self, message_callback: Callable[[str, str], None]):
        """Запускает все источники чата."""
        def handle_message(username: str, message: str):
            self._message_queue.put((username, message))
            message_callback(username, message)

        for source in self._sources:
            source.start(handle_message)
            print(f"[Chat] Источник подключён: {source.name}")

    def stop(self):
        """Останавливает все источники."""
        for source in self._sources:
            source.stop()

    def get_next_message(self, timeout: float = 1.0) -> tuple[str, str] | None:
        """Получает следующее сообщение из очереди."""
        try:
            return self._message_queue.get(timeout=timeout)
        except Empty:
            return None
