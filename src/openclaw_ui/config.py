"""Configuration loading from YAML."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG_PATH = Path.home() / ".openclaw-ui" / "config.yaml"


@dataclass
class AgentConfig:
    gateway_url: str = "http://100.127.118.49:18789"
    token: str = "open"
    agent_id: str = "main"


@dataclass
class WakeConfig:
    engine: str = "openwakeword"
    model: str = "hey_jarvis"
    threshold: float = 0.5


@dataclass
class WhisperConfig:
    model: str = "base.en"
    device: str = "cpu"


@dataclass
class DeepgramConfig:
    api_key: str = ""


@dataclass
class STTConfig:
    engine: str = "whisper"
    whisper: WhisperConfig = field(default_factory=WhisperConfig)
    deepgram: DeepgramConfig = field(default_factory=DeepgramConfig)


@dataclass
class PiperConfig:
    model: str = "en_US-lessac-medium"


@dataclass
class ElevenLabsConfig:
    api_key: str = ""
    voice_id: str = ""


@dataclass
class TTSConfig:
    engine: str = "piper"
    piper: PiperConfig = field(default_factory=PiperConfig)
    elevenlabs: ElevenLabsConfig = field(default_factory=ElevenLabsConfig)


@dataclass
class UIConfig:
    fullscreen: bool = True
    theme: str = "dark"


@dataclass
class AudioConfig:
    input_device: int | None = None
    output_device: int | None = None
    sample_rate: int = 16000


@dataclass
class AppConfig:
    agent: AgentConfig = field(default_factory=AgentConfig)
    wake: WakeConfig = field(default_factory=WakeConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)


def _apply_dict(obj: Any, data: dict) -> None:
    """Recursively apply dictionary values to a dataclass instance."""
    for key, value in data.items():
        if not hasattr(obj, key):
            continue
        current = getattr(obj, key)
        if isinstance(value, dict) and hasattr(current, "__dataclass_fields__"):
            _apply_dict(current, value)
        else:
            setattr(obj, key, value)


def load_config(path: Path | str | None = None) -> AppConfig:
    """Load configuration from a YAML file.

    Falls back to defaults if file doesn't exist.
    Environment variable OPENCLAW_UI_CONFIG overrides the path.
    """
    if path is None:
        env_path = os.environ.get("OPENCLAW_UI_CONFIG")
        path = Path(env_path) if env_path else DEFAULT_CONFIG_PATH

    path = Path(path)
    config = AppConfig()

    if path.exists():
        with open(path) as f:
            data = yaml.safe_load(f)
        if isinstance(data, dict):
            _apply_dict(config, data)

    return config
