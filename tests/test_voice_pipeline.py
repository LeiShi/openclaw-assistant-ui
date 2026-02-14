"""Tests for voice pipeline components."""

from unittest.mock import MagicMock

import numpy as np

from openclaw_ui.config import AppConfig, WakeConfig
from openclaw_ui.voice.stt.base import STTEngine
from openclaw_ui.voice.tts.base import TTSEngine


class MockSTT(STTEngine):
    def __init__(self):
        self.loaded = False
        self.result = "hello world"

    def load(self):
        self.loaded = True

    def transcribe(self, audio, sample_rate=16000):
        return self.result


class MockTTS(TTSEngine):
    def __init__(self):
        self.loaded = False

    def load(self):
        self.loaded = True

    def synthesize(self, text, sample_rate=22050):
        # Return 0.5s of silence
        samples = np.zeros(int(sample_rate * 0.5), dtype=np.int16)
        return samples, sample_rate


class TestSTTInterface:
    def test_mock_stt_loads(self):
        stt = MockSTT()
        stt.load()
        assert stt.loaded

    def test_mock_stt_transcribes(self):
        stt = MockSTT()
        stt.load()
        audio = np.zeros(16000, dtype=np.int16)
        result = stt.transcribe(audio)
        assert result == "hello world"


class TestTTSInterface:
    def test_mock_tts_loads(self):
        tts = MockTTS()
        tts.load()
        assert tts.loaded

    def test_mock_tts_synthesizes(self):
        tts = MockTTS()
        tts.load()
        audio, rate = tts.synthesize("hello")
        assert isinstance(audio, np.ndarray)
        assert rate == 22050
        assert len(audio) > 0


class TestConfigDefaults:
    def test_default_config(self):
        config = AppConfig()
        assert config.agent.gateway_url == "http://100.127.118.49:18789"
        assert config.stt.engine == "whisper"
        assert config.tts.engine == "piper"
        assert config.wake.model == "hey_jarvis"
        assert config.audio.sample_rate == 16000

    def test_wake_config(self):
        config = WakeConfig(model="custom_wake", threshold=0.7)
        assert config.model == "custom_wake"
        assert config.threshold == 0.7
