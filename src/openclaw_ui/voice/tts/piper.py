"""Piper local TTS engine."""

from __future__ import annotations

import io
import logging
import subprocess
import wave
from pathlib import Path

import numpy as np

from openclaw_ui.config import PiperConfig
from openclaw_ui.voice.tts.base import TTSEngine

logger = logging.getLogger(__name__)

PIPER_VOICES_DIR = Path.home() / ".openclaw-ui" / "piper-voices"
HF_BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"


def _resolve_model_path(model_name: str) -> Path:
    """Resolve a model name like 'en_US-lessac-medium' to a local .onnx path.

    Downloads the model from Hugging Face if not already cached.
    """
    onnx_file = PIPER_VOICES_DIR / f"{model_name}.onnx"
    json_file = PIPER_VOICES_DIR / f"{model_name}.onnx.json"

    if onnx_file.exists() and json_file.exists():
        logger.info("Piper voice found locally: %s", onnx_file)
        return onnx_file

    # Parse model name: en_US-lessac-medium → en/en_US/lessac/medium/
    parts = model_name.split("-")
    if len(parts) < 3:
        raise ValueError(
            f"Cannot parse model name '{model_name}'. "
            "Expected format: 'lang_REGION-name-quality' (e.g. en_US-lessac-medium)"
        )

    lang_region = parts[0]  # en_US
    lang = lang_region.split("_")[0]  # en
    voice_name = parts[1]  # lessac
    quality = parts[2]  # medium

    onnx_url = f"{HF_BASE_URL}/{lang}/{lang_region}/{voice_name}/{quality}/{model_name}.onnx"
    json_url = f"{onnx_url}.json"

    PIPER_VOICES_DIR.mkdir(parents=True, exist_ok=True)

    import requests

    for url, dest in [(onnx_url, onnx_file), (json_url, json_file)]:
        logger.info("Downloading %s → %s", url, dest)
        resp = requests.get(url, stream=True, timeout=120)
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        logger.info("Downloaded %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)

    return onnx_file


class PiperTTS(TTSEngine):
    """Text-to-speech using Piper (local neural TTS).

    Uses the piper command-line tool. Piper outputs raw WAV audio.
    """

    def __init__(self, config: PiperConfig) -> None:
        self._config = config
        self._model_path: Path | None = None

    def load(self) -> None:
        # Verify piper is installed
        try:
            result = subprocess.run(
                ["piper", "--help"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            logger.info("Piper TTS available")
        except FileNotFoundError:
            raise RuntimeError(
                "Piper not found. Install with: pip install piper-tts"
            )

        # Resolve model name to local .onnx file path, downloading if needed
        self._model_path = _resolve_model_path(self._config.model)
        logger.info("Piper TTS model ready: %s", self._model_path)

    def synthesize(
        self, text: str, sample_rate: int = 22050
    ) -> tuple[np.ndarray, int]:
        if not self._model_path:
            raise RuntimeError("Piper TTS not loaded; call load() first")

        logger.debug("Piper synthesizing: %r", text[:100])

        # Run piper to generate raw PCM output
        proc = subprocess.run(
            [
                "piper",
                "--model",
                str(self._model_path),
                "--output-raw",
            ],
            input=text.encode("utf-8"),
            capture_output=True,
            text=False,
            timeout=30,
        )

        if proc.returncode != 0:
            stderr = proc.stderr.decode(errors="replace")
            logger.error("Piper stderr: %s", stderr)
            raise RuntimeError(f"Piper TTS failed: {stderr}")

        # Piper outputs raw 16-bit 22050Hz mono PCM by default
        audio = np.frombuffer(proc.stdout, dtype=np.int16)
        actual_rate = 22050  # Piper default

        logger.debug("Piper output: %d samples at %d Hz", len(audio), actual_rate)
        return audio, actual_rate

    def close(self) -> None:
        self._model_path = None

