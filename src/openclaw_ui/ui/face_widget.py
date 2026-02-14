"""Animated agent face widget.

QPainter-based widget that draws a procedural character face with
expression transitions, idle blink animations, and lip sync input.
"""

from __future__ import annotations

from PyQt6.QtCore import (
    QPropertyAnimation,
    QRectF,
    QTimer,
    pyqtSlot,
)
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QWidget

from openclaw_ui.ui.face_renderer import EXPRESSIONS, FaceRenderer


ANIMATION_DURATION_MS = 300
FPS = 30


class FaceWidget(QWidget):
    """Animated agent face with expression changes and lip sync."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(200, 200)
        self.setObjectName("faceWidget")

        self._renderer = FaceRenderer(self)
        self._current_expression = "neutral"
        self._animations: list[QPropertyAnimation] = []

        # Repaint timer at target FPS
        self._paint_timer = QTimer(self)
        self._paint_timer.timeout.connect(self.update)
        self._paint_timer.start(1000 // FPS)

    def paintEvent(self, event: object) -> None:
        """Draw the face."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#1a1a2e"))
        rect = QRectF(self.rect())
        self._renderer.draw(painter, rect)
        painter.end()

    @pyqtSlot(str)
    def set_expression(self, name: str) -> None:
        """Smoothly transition to a named expression."""
        if name not in EXPRESSIONS:
            return
        if name == self._current_expression:
            return

        self._current_expression = name
        targets = EXPRESSIONS[name]

        # Stop any running animations
        for anim in self._animations:
            anim.stop()
        self._animations.clear()

        # Animate each parameter to its target
        for prop_name, target_val in targets.items():
            prop_bytes = prop_name.encode()
            anim = QPropertyAnimation(self._renderer, prop_bytes)
            anim.setDuration(ANIMATION_DURATION_MS)
            anim.setStartValue(getattr(self._renderer, prop_name))
            anim.setEndValue(target_val)
            anim.start()
            self._animations.append(anim)

    @pyqtSlot(float)
    def set_lip_sync(self, amplitude: float) -> None:
        """Set lip sync amount from audio amplitude (0.0 to 1.0)."""
        self._renderer.lip_sync_amount = max(0.0, min(1.0, amplitude))

    @property
    def renderer(self) -> FaceRenderer:
        return self._renderer
