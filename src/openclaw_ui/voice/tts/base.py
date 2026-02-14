"""Abstract base class for text-to-speech engines."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class TTSEngine(ABC):
    """Interface for text-to-speech engines."""

    @abstractmethod
    def load(self) -> None:
        """Load the model / initialize the engine."""

    @abstractmethod
    def synthesize(self, text: str, sample_rate: int = 22050) -> tuple[np.ndarray, int]:
        """Synthesize text to audio.

        Args:
            text: Text to synthesize.
            sample_rate: Desired output sample rate (hint; engine may use its own).

        Returns:
            Tuple of (audio_samples as int16 numpy array, actual sample rate).
        """

    def close(self) -> None:
        """Release resources."""
