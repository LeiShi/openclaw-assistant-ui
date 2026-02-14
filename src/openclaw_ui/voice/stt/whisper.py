"""faster-whisper local STT engine."""

from __future__ import annotations

import logging

import numpy as np

from openclaw_ui.config import WhisperConfig
from openclaw_ui.voice.stt.base import STTEngine

logger = logging.getLogger(__name__)


class WhisperSTT(STTEngine):
    """Speech-to-text using faster-whisper (CTranslate2-based)."""

    def __init__(self, config: WhisperConfig) -> None:
        self._config = config
        self._model = None

    def load(self) -> None:
        from faster_whisper import WhisperModel

        logger.info(
            "Loading Whisper model: %s on %s",
            self._config.model,
            self._config.device,
        )
        self._model = WhisperModel(
            self._config.model,
            device=self._config.device,
            compute_type="int8" if self._config.device == "cpu" else "float16",
        )
        logger.info("Whisper model loaded")

    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        if self._model is None:
            raise RuntimeError("Whisper model not loaded; call load() first")

        # faster-whisper expects float32 in [-1, 1]
        if audio.dtype == np.int16:
            audio = audio.astype(np.float32) / 32768.0

        segments, _info = self._model.transcribe(
            audio,
            language="en",
            beam_size=3,
            vad_filter=True,
        )

        text = " ".join(seg.text.strip() for seg in segments)
        return text.strip()

    def close(self) -> None:
        self._model = None
