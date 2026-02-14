"""ElevenLabs cloud TTS engine (optional)."""

from __future__ import annotations

import io
import logging
import wave

import numpy as np

from openclaw_ui.config import ElevenLabsConfig
from openclaw_ui.voice.tts.base import TTSEngine

logger = logging.getLogger(__name__)


class ElevenLabsTTS(TTSEngine):
    """Text-to-speech using ElevenLabs cloud API."""

    def __init__(self, config: ElevenLabsConfig) -> None:
        self._config = config
        self._client = None

    def load(self) -> None:
        from elevenlabs.client import ElevenLabs

        if not self._config.api_key:
            raise ValueError("ElevenLabs API key not configured")

        self._client = ElevenLabs(api_key=self._config.api_key)
        logger.info("ElevenLabs client initialized")

    def synthesize(
        self, text: str, sample_rate: int = 22050
    ) -> tuple[np.ndarray, int]:
        if self._client is None:
            raise RuntimeError("ElevenLabs not initialized; call load() first")

        voice_id = self._config.voice_id or "21m00Tcm4TlvDq8ikWAM"  # default Rachel

        audio_iter = self._client.generate(
            text=text,
            voice=voice_id,
            model="eleven_turbo_v2",
            output_format="pcm_22050",
        )

        # Collect all audio chunks
        audio_bytes = b"".join(audio_iter)
        audio = np.frombuffer(audio_bytes, dtype=np.int16)

        return audio, 22050

    def close(self) -> None:
        self._client = None
