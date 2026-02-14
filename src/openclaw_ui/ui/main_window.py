"""Main window layout for the OpenClaw Assistant UI.

Layout:
    ┌──────────────────────────────────────────────────┐
    │  Status Bar                                       │
    ├────────────────────┬─────────────────────────────┤
    │  Animated Face     │  Artifact Viewer             │
    │  (~30% width)      │  (~70% width)                │
    ├────────────────────┴─────────────────────────────┤
    │  Transcript Panel (~30% height)                   │
    ├──────────────────────────────────────────────────┤
    │  [Push-to-talk]  Volume ═══  [Settings]           │
    └──────────────────────────────────────────────────┘
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from openclaw_ui.config import UIConfig
from openclaw_ui.ui.artifact_panel import ArtifactPanel
from openclaw_ui.ui.face_widget import FaceWidget
from openclaw_ui.ui.status_bar import StatusBar
from openclaw_ui.ui.transcript_panel import TranscriptPanel


class MainWindow(QMainWindow):
    """Main application window with all UI panels."""

    push_to_talk_pressed = pyqtSignal()
    push_to_talk_released = pyqtSignal()

    def __init__(self, ui_config: UIConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ui_config = ui_config
        self.setWindowTitle("OpenClaw Assistant")
        self.setMinimumSize(800, 480)

        self._setup_ui()
        self._setup_kiosk(ui_config)

        # Hide cursor after 3 seconds of inactivity
        self._cursor_timer = QTimer(self)
        self._cursor_timer.timeout.connect(self._hide_cursor)
        self._cursor_timer.setSingleShot(True)
        self.setMouseTracking(True)

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Status bar ---
        self.status_bar = StatusBar()
        root_layout.addWidget(self.status_bar)

        # --- Main content area (vertical splitter: top panels / transcript) ---
        main_splitter = QSplitter(Qt.Orientation.Vertical)
        root_layout.addWidget(main_splitter, 1)

        # Top: horizontal splitter (face | artifact)
        top_splitter = QSplitter(Qt.Orientation.Horizontal)

        self.face_widget = FaceWidget()
        top_splitter.addWidget(self.face_widget)

        self.artifact_panel = ArtifactPanel()
        top_splitter.addWidget(self.artifact_panel)

        # 30% face, 70% artifact
        top_splitter.setStretchFactor(0, 3)
        top_splitter.setStretchFactor(1, 7)

        main_splitter.addWidget(top_splitter)

        # Bottom: transcript
        self.transcript_panel = TranscriptPanel()
        main_splitter.addWidget(self.transcript_panel)

        # 70% top, 30% transcript
        main_splitter.setStretchFactor(0, 7)
        main_splitter.setStretchFactor(1, 3)

        # --- Bottom control bar ---
        controls = QWidget()
        controls.setObjectName("controlBar")
        controls.setFixedHeight(48)
        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(12, 4, 12, 4)

        self._ptt_button = QPushButton("Push to Talk")
        self._ptt_button.setObjectName("pttButton")
        self._ptt_button.setCheckable(False)
        self._ptt_button.pressed.connect(self.push_to_talk_pressed)
        self._ptt_button.released.connect(self.push_to_talk_released)
        controls_layout.addWidget(self._ptt_button)

        controls_layout.addSpacing(20)

        vol_label = QPushButton("Vol")
        vol_label.setFlat(True)
        vol_label.setEnabled(False)
        controls_layout.addWidget(vol_label)

        self._volume_slider = QSlider(Qt.Orientation.Horizontal)
        self._volume_slider.setObjectName("volumeSlider")
        self._volume_slider.setRange(0, 100)
        self._volume_slider.setValue(80)
        self._volume_slider.setMaximumWidth(200)
        controls_layout.addWidget(self._volume_slider)

        controls_layout.addStretch()

        root_layout.addWidget(controls)

    def _setup_kiosk(self, config: UIConfig) -> None:
        """Configure fullscreen/kiosk mode."""
        if config.fullscreen:
            self.setWindowFlags(
                Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            )
            self.showFullScreen()

    def keyPressEvent(self, event: object) -> None:
        """Handle key presses - Escape exits fullscreen."""
        from PyQt6.QtCore import QEvent
        from PyQt6.QtGui import QKeyEvent

        if isinstance(event, QKeyEvent):
            if event.key() == Qt.Key.Key_Escape:
                if self.isFullScreen():
                    self.setWindowFlags(Qt.WindowType.Widget)
                    self.showNormal()
                    return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event: object) -> None:
        """Show cursor on mouse move, hide after inactivity."""
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self._cursor_timer.start(3000)
        super().mouseMoveEvent(event)

    def _hide_cursor(self) -> None:
        if self.isFullScreen():
            self.setCursor(QCursor(Qt.CursorShape.BlankCursor))

    @property
    def volume(self) -> int:
        return self._volume_slider.value()
