"""Abstract base class for speech-to-text engines."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class STTEngine(ABC):
    """Interface for speech-to-text engines."""

    @abstractmethod
    def load(self) -> None:
        """Load the model / initialize the engine."""

    @abstractmethod
    def transcribe(self, audio: np.ndarray, sample_rate: int = 16000) -> str:
        """Transcribe an audio buffer to text.

        Args:
            audio: numpy array of float32 or int16 samples
            sample_rate: sample rate in Hz

        Returns:
            Transcribed text string.
        """

    def close(self) -> None:
        """Release resources."""
