"""QApplication setup and signal wiring.

Creates the application, main window, voice pipeline, and agent client,
then connects all the signals between them.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QThread

# QtWebEngineWidgets MUST be imported before QApplication is created.
# This is a Qt requirement for the embedded Chromium engine.
try:
    import PyQt6.QtWebEngineWidgets  # noqa: F401
except ImportError:
    pass

from PyQt6.QtWidgets import QApplication

from openclaw_ui.agent.client import AgentClient, AgentWorker
from openclaw_ui.config import AppConfig
from openclaw_ui.ui.main_window import MainWindow
from openclaw_ui.voice.pipeline import PipelineThread, VoicePipeline
from openclaw_ui.voice.stt.base import STTEngine
from openclaw_ui.voice.tts.base import TTSEngine

logger = logging.getLogger(__name__)

ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "assets"
STYLES_DIR = ASSETS_DIR / "styles"


def _create_stt_engine(config: AppConfig) -> STTEngine:
    """Create the configured STT engine."""
    engine_name = config.stt.engine.lower()

    if engine_name == "whisper":
        from openclaw_ui.voice.stt.whisper import WhisperSTT

        return WhisperSTT(config.stt.whisper)
    elif engine_name == "deepgram":
        from openclaw_ui.voice.stt.deepgram import DeepgramSTT

        return DeepgramSTT(config.stt.deepgram)
    else:
        raise ValueError(f"Unknown STT engine: {engine_name}")


def _create_tts_engine(config: AppConfig) -> TTSEngine:
    """Create the configured TTS engine."""
    engine_name = config.tts.engine.lower()

    if engine_name == "piper":
        from openclaw_ui.voice.tts.piper import PiperTTS

        return PiperTTS(config.tts.piper)
    elif engine_name == "elevenlabs":
        from openclaw_ui.voice.tts.elevenlabs import ElevenLabsTTS

        return ElevenLabsTTS(config.tts.elevenlabs)
    else:
        raise ValueError(f"Unknown TTS engine: {engine_name}")


def _load_stylesheet() -> str:
    """Load the QSS dark theme stylesheet."""
    qss_path = STYLES_DIR / "theme.qss"
    if qss_path.exists():
        return qss_path.read_text()
    return ""


class AppController:
    """Orchestrates all components and their signal connections."""

    def __init__(self, config: AppConfig, window: MainWindow) -> None:
        self._config = config
        self._window = window
        self._agent_client = AgentClient(config.agent)
        self._current_worker: AgentWorker | None = None
        self._last_directive_expression: str | None = None

        # Voice pipeline
        stt = _create_stt_engine(config)
        tts = _create_tts_engine(config)
        self._pipeline = VoicePipeline(config, stt, tts)
        self._pipeline_thread = PipelineThread(self._pipeline)

        self._connect_signals()

    def _connect_signals(self) -> None:
        w = self._window
        p = self._pipeline
        a = self._agent_client

        # Pipeline → UI
        p.state_changed.connect(w.status_bar.set_pipeline_state)
        p.wake_detected.connect(lambda: w.face_widget.set_expression("listening"))
        p.transcript_partial.connect(w.transcript_panel.update_partial)
        p.transcript_final.connect(w.transcript_panel.add_user_message)
        p.lip_sync.connect(w.face_widget.set_lip_sync)
        p.error.connect(w.status_bar.show_error)

        # Pipeline → Agent (send transcribed text to agent)
        p.agent_text.connect(self._send_to_agent)

        # Agent → UI
        a.response_chunk.connect(w.transcript_panel.append_agent_chunk)
        a.response_done.connect(self._on_agent_response_done)
        a.directive_received.connect(self._handle_directive)
        a.connection_status.connect(w.status_bar.set_agent_connected)
        a.error.connect(w.status_bar.show_error)

        # Push-to-talk
        w.push_to_talk_pressed.connect(p.start_ptt)
        w.push_to_talk_released.connect(p.stop_ptt)

    def start(self) -> None:
        """Start the voice pipeline thread."""
        self._pipeline_thread.start()

    def stop(self) -> None:
        """Stop the voice pipeline."""
        self._pipeline.stop()
        self._pipeline_thread.wait(5000)

    def _send_to_agent(self, text: str) -> None:
        """Send transcribed text to the agent in a worker thread."""
        logger.info("Sending transcribed text to agent: %r", text)
        self._last_directive_expression = None  # reset for new request
        if self._current_worker is not None and self._current_worker.isRunning():
            self._current_worker.wait(2000)

        self._window.face_widget.set_expression("thinking")
        self._current_worker = AgentWorker(self._agent_client, text)
        self._current_worker.start()

    def _on_agent_response_done(self, text: str) -> None:
        """Handle completed agent response - trigger TTS."""
        logger.info("Agent response done, text length=%d", len(text))
        self._window.transcript_panel.finish_agent_stream()

        # Don't reset expression to neutral -- keep the last directive expression
        # (it will return to neutral after TTS playback finishes)
        if self._last_directive_expression is None:
            # No expression directive was received, go back to neutral
            self._window.face_widget.set_expression("neutral")

        # Speak the response in the pipeline thread
        if text.strip():
            logger.info("Starting TTS for response")
            # Use a simple thread for TTS playback to not block the UI
            self._tts_thread = _TTSThread(self._pipeline, text)
            self._tts_thread.finished.connect(self._on_tts_finished)
            self._tts_thread.start()
        else:
            self._on_tts_finished()

    def _on_tts_finished(self) -> None:
        """Reset face to neutral after TTS playback completes."""
        logger.info("TTS finished, resetting expression to neutral")
        self._window.face_widget.set_expression("neutral")
        self._last_directive_expression = None

    def _handle_directive(self, directive: dict) -> None:
        """Route a UI directive to the appropriate handler."""
        action = directive.get("action", "")
        logger.info("Handling directive: action=%r, full=%s", action, directive)

        if action == "expression":
            expression = directive.get("value", "neutral")
            logger.info("Setting face expression to: %r", expression)
            self._last_directive_expression = expression
            self._window.face_widget.set_expression(expression)
        else:
            # Artifact directives
            self._window.artifact_panel.handle_directive(directive)


class _TTSThread(QThread):
    """Simple thread to run TTS playback without blocking the UI."""

    def __init__(self, pipeline: VoicePipeline, text: str) -> None:
        super().__init__()
        self._pipeline = pipeline
        self._text = text

    def run(self) -> None:
        self._pipeline.speak(self._text)


def create_app(config: AppConfig) -> tuple[QApplication, MainWindow]:
    """Create and configure the QApplication and main window."""
    import sys

    app = QApplication(sys.argv)
    app.setApplicationName("OpenClaw Assistant")

    # Load stylesheet
    stylesheet = _load_stylesheet()
    if stylesheet:
        app.setStyleSheet(stylesheet)

    # Create main window
    window = MainWindow(config.ui)

    # Create controller and wire everything
    controller = AppController(config, window)
    controller.start()

    # Store controller reference so it doesn't get garbage collected
    window._controller = controller  # type: ignore[attr-defined]

    # Clean up on quit
    app.aboutToQuit.connect(controller.stop)

    return app, window
