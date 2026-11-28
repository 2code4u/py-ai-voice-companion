"""
Реализация Avatar через VTube Studio API.

Замена: создайте класс, наследующийся от BaseAvatar, и замените ядро в Orchestrator.
"""

import requests
from typing import Optional
from avatar.base_avatar import BaseAvatar


class VTubeAvatar(BaseAvatar):
    """Avatar-модуль на базе VTube Studio API."""

    def __init__(self, plugin_id: str, api_key: str, base_url: str = "http://localhost:8080"):
        """
        Args:
            plugin_id: ID плагина (регистрируется в настройках VTube Studio)
            api_key: API ключ из настроек VTube Studio
            base_url: URL API VTube Studio
        """
        self.plugin_id = plugin_id
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._model_id: Optional[str] = None
        self._part_ids: dict[str, str] = {}

    def _request(self, endpoint: str, data: dict = None) -> dict:
        """Отправляет запрос к VTube Studio API."""
        url = f"{self.base_url}/api/v1/{endpoint}"
        headers = {
            "X-PluginId": self.plugin_id,
            "X-API-Key": self.api_key,
        }
        payload = data or {}
        print(f"[Avatar] REQUEST: {endpoint} -> {payload}")
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=5)
            result = resp.json()
            print(f"[Avatar] RESPONSE: {result}")
            return result
        except Exception as e:
            print(f"[Avatar] Ошибка API: {e}")
            return {}

    def connect(self) -> bool:
        """Подключается к VTube Studio и загружает текущую модель."""
        result = self._request("get_current_model")
        if result.get("success"):
            self._model_id = result.get("model_id")
            self._load_model_parts()
            self._connected = True
            print(f"[Avatar] Подключено к модели: {result.get('model_name', 'unknown')}")
            return True
        else:
            print("[Avatar] Не удалось подключиться к VTube Studio")
            self._connected = False
            return False

    def _load_model_parts(self):
        """Загружает ID частей лица для липсинка."""
        if not self._model_id:
            return
        result = self._request("get_model_parts")
        if result.get("success"):
            parts = result.get("parts", {})
            for layer_name, layer_data in parts.get("layers", {}).items():
                for param_name, param_id in layer_data.items():
                    if any(kw in param_name.lower() for kw in ["mouth", "lip", "口"]):
                        self._part_ids["mouth"] = param_id
                    if any(kw in param_name.lower() for kw in ["eye", "目"]):
                        self._part_ids["eye"] = param_id

    def set_emotion(self, emotion: str):
        """Устанавливает эмоцию аватара через стандартные параметры VTube Studio."""
        if not self._model_id:
            print("[Avatar] Модель не подключена")
            return
        print(f"[Avatar] Эмоция: {emotion}")

        # Карта эмоций VTube Studio (стандартные параметры)
        emotion_params = {
            "happy": ("Breath", 0.5),
            "angry": ("Frown", 1.0),
            "sad": ("Sad", 1.0),
            "surprised": ("Surprise", 1.0),
            "exhausted": ("Faint", 1.0),
            "normal": ("Breath", 0.3),
        }

        if emotion not in emotion_params:
            print(f"[Avatar] Неизвестная эмоция: {emotion}, пропускаю")
            return

        param_id, value = emotion_params[emotion]
        self._request("set_param_float", {
            "model_id": self._model_id,
            "param_id": param_id,
            "value": value,
            "transition_ms": 200,
        })

    def set_mouth_open(self, value: float, transition_ms: int = 100):
        """Устанавливает открытие рта для липсинка."""
        if not self._model_id:
            return
        # Защита от передачи False вместо float
        if value is False:
            value = 0.0
        param_id = self._part_ids.get("mouth", "MouthOpen")
        self._request("set_param_float", {
            "model_id": self._model_id,
            "param_id": param_id,
            "value": value,
            "transition_ms": transition_ms,
        })

    def trigger_animation(self, animation_id: str):
        """Запускает анимацию по ID."""
        if not self._model_id:
            return
        self._request("trigger_animation", {
            "model_id": self._model_id,
            "animation_id": animation_id,
        })


# ==========================================
# ПРИМЕР: Как создать свою реализацию Avatar
# ==========================================

"""
class VSeeFaceAvatar(BaseAvatar):
    '''Avatar-модуль на базе VSeeFace.'''
    def __init__(self, port: int = 7001):
        self.port = port
        self._connected = False

    def connect(self) -> bool:
        # Подключение к VSeeFace через WebSocket
        # ...
        self._connected = True
        return True

    def set_emotion(self, emotion: str):
        # Отправка эмоции через VSeeFace API
        # ...
        pass

    def set_mouth_open(self, value: float, transition_ms: int = 100):
        # Управление mouth tracking через VSeeFace
        # ...
        pass
"""
