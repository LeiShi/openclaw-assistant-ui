"""HTTP/SSE client for communicating with the OpenClaw Gateway.

Uses the OpenAI-compatible chat completions endpoint with SSE streaming.
Runs in a QThread and emits Qt signals for streaming text and directives.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from PyQt6.QtCore import QObject, QThread, pyqtSignal

from openclaw_ui.agent.parser import StreamingDirectiveParser
from openclaw_ui.config import AgentConfig

logger = logging.getLogger(__name__)

PI_UI_SYSTEM_MESSAGE = (
    "[pi-ui] This message is from the Raspberry Pi desktop assistant UI. "
    "You have a visual display with an animated face and an artifact panel. "
    "Use your pi-ui skill to include expression and artifact directives in "
    "your responses. Keep spoken text concise as it will be read aloud via TTS."
)


class AgentClient(QObject):
    """Async-style agent client that communicates via Qt signals."""

    # Signals
    response_chunk = pyqtSignal(str)  # visible text chunk
    response_done = pyqtSignal(str)  # full visible response text
    directive_received = pyqtSignal(dict)  # parsed UI directive
    error = pyqtSignal(str)  # error message
    connection_status = pyqtSignal(bool)  # connected/disconnected

    def __init__(self, config: AgentConfig, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._base_url = config.gateway_url.rstrip("/")
        self._headers = {
            "Content-Type": "application/json",
            "x-openclaw-agent-id": config.agent_id,
        }
        if config.token:
            self._headers["Authorization"] = f"Bearer {config.token}"

    def send_message(self, text: str) -> None:
        """Send a user message to the agent. Must be called from a worker thread."""
        logger.info("Sending message to agent: %r", text)
        parser = StreamingDirectiveParser()
        full_visible = ""
        full_raw = ""  # accumulate raw response for logging

        body = {
            "model": "openclaw",
            "messages": [
                {"role": "system", "content": PI_UI_SYSTEM_MESSAGE},
                {"role": "user", "content": text},
            ],
            "stream": True,
            "user": "pi-ui-client",
        }

        try:
            with httpx.Client(timeout=60.0) as client:
                with client.stream(
                    "POST",
                    f"{self._base_url}/v1/chat/completions",
                    headers=self._headers,
                    json=body,
                ) as response:
                    response.raise_for_status()
                    self.connection_status.emit(True)

                    for line in response.iter_lines():
                        if not line.startswith("data: "):
                            continue

                        data_str = line[6:]  # strip "data: "
                        if data_str.strip() == "[DONE]":
                            break

                        try:
                            data = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue

                        delta = _extract_delta(data)
                        if not delta:
                            continue

                        full_raw += delta
                        logger.debug("SSE delta: %r", delta)

                        result = parser.feed(delta)

                        if result.visible_text:
                            full_visible += result.visible_text
                            self.response_chunk.emit(result.visible_text)

                        for directive in result.directives:
                            logger.info("Directive parsed: %s", directive)
                            self.directive_received.emit(directive)

            # Flush any remaining buffered text
            result = parser.flush()
            if result.visible_text:
                full_visible += result.visible_text
                self.response_chunk.emit(result.visible_text)

            logger.info("Full raw response:\n%s", full_raw)
            logger.info("Full visible response:\n%s", full_visible.strip())
            self.response_done.emit(full_visible.strip())

        except httpx.HTTPStatusError as exc:
            msg = f"Agent HTTP error: {exc.response.status_code}"
            logger.error(msg)
            self.error.emit(msg)
            self.connection_status.emit(False)
        except httpx.ConnectError:
            msg = f"Cannot connect to agent at {self._base_url}"
            logger.error(msg)
            self.error.emit(msg)
            self.connection_status.emit(False)
        except Exception as exc:
            msg = f"Agent error: {exc}"
            logger.exception(msg)
            self.error.emit(msg)


class AgentWorker(QThread):
    """Worker thread that sends a single message and streams the response."""

    def __init__(
        self, client: AgentClient, text: str, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._client = client
        self._text = text

    def run(self) -> None:
        self._client.send_message(self._text)


def _extract_delta(data: dict[str, Any]) -> str | None:
    """Extract text delta from an SSE chat completion chunk."""
    try:
        choices = data.get("choices", [])
        if not choices:
            return None
        delta = choices[0].get("delta", {})
        return delta.get("content")
    except (IndexError, KeyError, TypeError):
        return None
