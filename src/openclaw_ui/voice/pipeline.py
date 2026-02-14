"""Voice pipeline state machine and orchestration.

State machine:
    IDLE ──(wake word)──→ LISTENING
    LISTENING ──(silence/end)──→ PROCESSING
    PROCESSING ──(response ready)──→ SPEAKING
    SPEAKING ──(TTS done)──→ IDLE
    LISTENING ──(timeout 10s)──→ IDLE
    Any ──(error)──→ IDLE

Runs in a QThread. Audio is captured continuously via PyAudio.
"""

from __future__ import annotations

import enum
import logging
import time

import numpy as np
import pyaudio
import sounddevice as sd
import webrtcvad
from PyQt6.QtCore import QObject, QThread, pyqtSignal

from openclaw_ui.config import AppConfig
from openclaw_ui.voice.stt.base import STTEngine
from openclaw_ui.voice.tts.base import TTSEngine
from openclaw_ui.voice.wake import WakeWordDetector

logger = logging.getLogger(__name__)

FRAME_DURATION_MS = 30  # WebRTC VAD requires 10, 20, or 30 ms frames
SAMPLE_RATE = 16000
FRAME_SIZE = int(SAMPLE_RATE * FRAME_DURATION_MS / 1000)  # 480 samples
WAKE_FRAME_SIZE = 1280  # OpenWakeWord expects 80ms frames (1280 samples at 16kHz)
LISTEN_TIMEOUT_S = 10.0
SILENCE_AFTER_SPEECH_S = 1.5  # silence duration to end utterance


class PipelineState(enum.Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"


class VoicePipeline(QObject):
    """Voice pipeline running wake word → STT → agent → TTS."""

    # Signals
    state_changed = pyqtSignal(str)
    wake_detected = pyqtSignal()
    transcript_partial = pyqtSignal(str)
    transcript_final = pyqtSignal(str)
    agent_text = pyqtSignal(str)  # text to send to agent
    lip_sync = pyqtSignal(float)  # amplitude 0-1 for face
    error = pyqtSignal(str)

    def __init__(
        self,
        config: AppConfig,
        stt_engine: STTEngine,
        tts_engine: TTSEngine,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._wake = WakeWordDetector(config.wake)
        self._stt = stt_engine
        self._tts = tts_engine
        self._state = PipelineState.IDLE
        self._running = False
        self._ptt_active = False
        self._wake_buffer = np.array([], dtype=np.int16)

        # VAD for silence detection
        self._vad = webrtcvad.Vad(2)  # aggressiveness 0-3

    @property
    def state(self) -> PipelineState:
        return self._state

    def _set_state(self, state: PipelineState) -> None:
        if state != self._state:
            self._state = state
            self.state_changed.emit(state.value.upper())
            logger.debug("Pipeline state: %s", state.value)

    def start_ptt(self) -> None:
        """Trigger push-to-talk (skip wake word, go to LISTENING)."""
        self._ptt_active = True

    def stop_ptt(self) -> None:
        """Release push-to-talk."""
        self._ptt_active = False

    def run_loop(self) -> None:
        """Main pipeline loop. Call this from a worker thread."""
        self._running = True

        # Load models
        try:
            logger.info("Loading wake word model...")
            self._wake.load()
            logger.info("Loading STT engine...")
            self._stt.load()
            logger.info("Loading TTS engine...")
            self._tts.load()
        except Exception as exc:
            self.error.emit(f"Failed to load models: {exc}")
            logger.exception("Model loading failed")
            return

        # Open audio input stream
        pa = pyaudio.PyAudio()
        input_device = self._config.audio.input_device

        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                input_device_index=input_device,
                frames_per_buffer=FRAME_SIZE,
            )
        except Exception as exc:
            self.error.emit(f"Failed to open microphone: {exc}")
            pa.terminate()
            return

        self._set_state(PipelineState.IDLE)

        try:
            while self._running:
                self._process_one_cycle(stream)
        except Exception as exc:
            self.error.emit(f"Pipeline error: {exc}")
            logger.exception("Pipeline error")
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()
            self._stt.close()
            self._tts.close()

    def stop(self) -> None:
        """Signal the pipeline to stop."""
        self._running = False

    def _process_one_cycle(self, stream: object) -> None:
        """Run one cycle of the state machine."""
        if self._state == PipelineState.IDLE:
            self._do_idle(stream)
        elif self._state == PipelineState.LISTENING:
            self._do_listening(stream)
        # PROCESSING and SPEAKING are driven by callbacks, not the audio loop

    def _do_idle(self, stream: object) -> None:
        """In IDLE state: listen for wake word or PTT."""
        # Check PTT
        if self._ptt_active:
            self.wake_detected.emit()
            self._set_state(PipelineState.LISTENING)
            return

        frame_bytes = stream.read(FRAME_SIZE, exception_on_overflow=False)
        audio = np.frombuffer(frame_bytes, dtype=np.int16)

        # Buffer frames for OpenWakeWord (needs 1280-sample chunks)
        self._wake_buffer = np.append(self._wake_buffer, audio)
        if len(self._wake_buffer) >= WAKE_FRAME_SIZE:
            wake_chunk = self._wake_buffer[:WAKE_FRAME_SIZE]
            self._wake_buffer = self._wake_buffer[WAKE_FRAME_SIZE:]
            if self._wake.process_frame(wake_chunk):
                self._wake_buffer = np.array([], dtype=np.int16)
                self.wake_detected.emit()
                self._set_state(PipelineState.LISTENING)

    def _do_listening(self, stream: object) -> None:
        """In LISTENING state: capture audio, detect silence end."""
        frames: list[bytes] = []
        speech_started = False
        silence_frames = 0
        silence_threshold = int(SILENCE_AFTER_SPEECH_S * 1000 / FRAME_DURATION_MS)
        start_time = time.monotonic()

        while self._running and self._state == PipelineState.LISTENING:
            # Timeout check
            if time.monotonic() - start_time > LISTEN_TIMEOUT_S:
                logger.info("Listen timeout, returning to IDLE")
                self._set_state(PipelineState.IDLE)
                return

            # PTT release check
            if not self._ptt_active and self._state == PipelineState.LISTENING:
                pass  # continue normal flow (wake-word triggered)

            frame_bytes = stream.read(FRAME_SIZE, exception_on_overflow=False)
            frames.append(frame_bytes)

            # VAD check
            try:
                is_speech = self._vad.is_speech(frame_bytes, SAMPLE_RATE)
            except Exception:
                is_speech = True  # assume speech if VAD fails

            if is_speech:
                speech_started = True
                silence_frames = 0
            elif speech_started:
                silence_frames += 1
                if silence_frames >= silence_threshold:
                    break

        if not frames:
            self._set_state(PipelineState.IDLE)
            return

        # Combine and transcribe
        self._set_state(PipelineState.PROCESSING)
        all_audio = np.frombuffer(b"".join(frames), dtype=np.int16)

        try:
            text = self._stt.transcribe(all_audio, SAMPLE_RATE)
        except Exception as exc:
            self.error.emit(f"STT error: {exc}")
            self._set_state(PipelineState.IDLE)
            return

        text = text.strip()
        if not text:
            self._set_state(PipelineState.IDLE)
            return

        self.transcript_final.emit(text)
        self.agent_text.emit(text)
        # State transitions to SPEAKING when TTS is triggered by app.py

    def speak(self, text: str) -> None:
        """Synthesize and play text via TTS. Call from the pipeline thread."""
        logger.info("TTS speak called, text length=%d", len(text))
        self._set_state(PipelineState.SPEAKING)

        try:
            audio, rate = self._tts.synthesize(text)
            logger.info("TTS synthesis complete: %d samples at %d Hz", len(audio), rate)
        except Exception as exc:
            logger.exception("TTS synthesis failed")
            self.error.emit(f"TTS error: {exc}")
            self._set_state(PipelineState.IDLE)
            return

        # Play audio using a continuous output stream to avoid ALSA underruns.
        # A callback feeds frames from the buffer without gaps.
        try:
            import threading

            output_device = self._config.audio.output_device
            position = 0  # read cursor into the audio buffer
            lock = threading.Lock()
            lip_chunk_size = int(rate * 0.05)  # 50ms for lip sync sampling

            def _audio_callback(outdata, frames, time_info, status):
                nonlocal position
                with lock:
                    end = position + frames
                    if end <= len(audio):
                        outdata[:, 0] = audio[position:end]
                    else:
                        # Pad with silence at the end
                        valid = len(audio) - position
                        if valid > 0:
                            outdata[:valid, 0] = audio[position : len(audio)]
                        outdata[max(valid, 0) :, 0] = 0
                    position = end

            with sd.OutputStream(
                samplerate=rate,
                channels=1,
                dtype="int16",
                device=output_device,
                callback=_audio_callback,
                blocksize=1024,
            ) as stream:
                # Emit lip sync while audio plays
                while self._running:
                    with lock:
                        pos = position
                    if pos >= len(audio):
                        break

                    # Compute amplitude for the current window
                    window_start = max(0, pos - lip_chunk_size)
                    window = audio[window_start:pos]
                    if len(window) > 0:
                        amplitude = float(np.abs(window).mean()) / 16384.0
                        self.lip_sync.emit(min(amplitude, 1.0))

                    sd.sleep(50)  # ~50ms between lip sync updates

            self.lip_sync.emit(0.0)
            logger.info("TTS playback complete")
        except Exception as exc:
            logger.exception("TTS playback failed")
            self.error.emit(f"Audio playback error: {exc}")

        self._set_state(PipelineState.IDLE)


class PipelineThread(QThread):
    """Worker thread for the voice pipeline."""

    def __init__(self, pipeline: VoicePipeline, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pipeline = pipeline

    def run(self) -> None:
        self._pipeline.run_loop()

    def stop(self) -> None:
        self._pipeline.stop()
        self.wait(5000)
