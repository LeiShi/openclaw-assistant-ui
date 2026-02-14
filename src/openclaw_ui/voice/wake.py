"""OpenWakeWord integration for wake word detection.

Processes audio frames and detects when the configured wake word is spoken.
"""

from __future__ import annotations

import logging

import numpy as np

from openclaw_ui.config import WakeConfig

logger = logging.getLogger(__name__)


class WakeWordDetector:
    """Wraps OpenWakeWord for continuous wake word detection."""

    def __init__(self, config: WakeConfig) -> None:
        self._config = config
        self._model = None
        self._threshold = config.threshold

    def load(self) -> None:
        """Load the wake word model. Call once before processing frames."""
        import openwakeword
        from openwakeword.model import Model

        # Download default models if needed
        openwakeword.utils.download_models()

        self._model = Model(
            wakeword_models=[self._config.model],
            inference_framework="onnx",
        )
        logger.info("Wake word model loaded: %s", self._config.model)

    def process_frame(self, audio_frame: np.ndarray) -> bool:
        """Process a 16kHz int16 audio frame.

        Args:
            audio_frame: numpy array of int16 samples at 16kHz

        Returns:
            True if wake word was detected in this frame.
        """
        if self._model is None:
            raise RuntimeError("Wake word model not loaded; call load() first")

        # OpenWakeWord expects int16 numpy arrays
        prediction = self._model.predict(audio_frame)

        # Check all model scores against threshold
        for model_name, score in prediction.items():
            if score >= self._threshold:
                logger.info(
                    "Wake word detected: %s (score=%.3f)", model_name, score
                )
                self._model.reset()
                return True

        return False

    def reset(self) -> None:
        """Reset internal state (e.g., after wake word detected)."""
        if self._model is not None:
            self._model.reset()
