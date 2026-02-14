"""Status bar with connection state and pipeline state indicators."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget


class StatusBar(QWidget):
    """Horizontal status bar showing pipeline state and connection info."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusBar")
        self.setFixedHeight(32)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(16)

        self._pipeline_indicator = QLabel("\u25cf Idle")
        self._pipeline_indicator.setObjectName("pipelineIndicator")
        layout.addWidget(self._pipeline_indicator)

        self._agent_indicator = QLabel("\u25cf Agent: --")
        self._agent_indicator.setObjectName("agentIndicator")
        layout.addWidget(self._agent_indicator)

        layout.addStretch()

        self._error_label = QLabel("")
        self._error_label.setObjectName("errorLabel")
        self._error_label.setStyleSheet("color: #ff6b6b;")
        layout.addWidget(self._error_label)

    @pyqtSlot(str)
    def set_pipeline_state(self, state: str) -> None:
        """Update pipeline state indicator."""
        colors = {
            "IDLE": "#888888",
            "LISTENING": "#4ecdc4",
            "PROCESSING": "#f9ca24",
            "SPEAKING": "#6c5ce7",
        }
        color = colors.get(state.upper(), "#888888")
        self._pipeline_indicator.setText(f"\u25cf {state.capitalize()}")
        self._pipeline_indicator.setStyleSheet(f"color: {color}; font-weight: bold;")

    @pyqtSlot(bool)
    def set_agent_connected(self, connected: bool) -> None:
        """Update agent connection indicator."""
        if connected:
            self._agent_indicator.setText("\u25cf Agent: OK")
            self._agent_indicator.setStyleSheet("color: #4ecdc4;")
        else:
            self._agent_indicator.setText("\u25cf Agent: Disconnected")
            self._agent_indicator.setStyleSheet("color: #ff6b6b;")

    @pyqtSlot(str)
    def show_error(self, message: str) -> None:
        """Show an error message in the status bar."""
        self._error_label.setText(message)

    @pyqtSlot()
    def clear_error(self) -> None:
        self._error_label.setText("")
