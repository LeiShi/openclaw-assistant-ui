"""Deepgram cloud STT engine (optional)."""

from __future__ import annotations

import io
import logging
import wave

import numpy as np

from openclaw_ui.config import DeepgramConfig
from openclaw_ui.voice.stt.base import STTEngine

logger = logging.getLogger(__name__)


class DeepgramSTT(STTEngine):
    """Speech-to-text using Deepgram cloud API."""

    def __init__(self, config: DeepgramConfig) -> None:
        self._config = config
        self._client = None

    def load(self) -> None:
        from deepgram import DeepgramClient

        if not self._config.api_key:
            raise ValueError("Deepgram API key not configured")

        self._client = DeepgramClient(self._config.api_key)
        logger.info("Deepgram client initialized")

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        if self._client is None:
            raise RuntimeError("Deepgram client not initialized; call load() first")

        from deepgram import PrerecordedOptions

        # Convert to int16 WAV bytes
        if audio.dtype == np.float32:
            audio = (audio * 32768).astype(np.int16)

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio.tobytes())

        payload = {"buffer": buf.getvalue()}
        options = PrerecordedOptions(
            model="nova-2",
            language="en",
            smart_format=True,
        )

        response = self._client.listen.rest.v("1").transcribe_file(payload, options)
        transcript = (
            response.results.channels[0].alternatives[0].transcript
        )
        return transcript.strip()

    def close(self) -> None:
        self._client = None
