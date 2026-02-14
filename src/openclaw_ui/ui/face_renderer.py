"""Face component drawing and animation logic.

Holds the face parameter model (eye openness, mouth curve, etc.) and
provides QPainter drawing routines. Parameters are exposed as Qt properties
for smooth animation via QPropertyAnimation.
"""

from __future__ import annotations

import math
import random

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtProperty
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)


# Expression preset target values
EXPRESSIONS: dict[str, dict[str, float]] = {
    "neutral": {
        "eye_openness": 0.7,
        "mouth_curve": 0.0,
        "mouth_openness": 0.0,
        "eyebrow_angle": 0.0,
        "eyebrow_raise": 0.0,
        "head_tilt": 0.0,
    },
    "happy": {
        "eye_openness": 0.5,
        "mouth_curve": 0.6,
        "mouth_openness": 0.1,
        "eyebrow_angle": 0.0,
        "eyebrow_raise": 0.1,
        "head_tilt": 0.0,
    },
    "thinking": {
        "eye_openness": 0.4,
        "mouth_curve": -0.1,
        "mouth_openness": 0.0,
        "eyebrow_angle": 0.3,
        "eyebrow_raise": 0.2,
        "head_tilt": 0.1,
    },
    "surprised": {
        "eye_openness": 1.0,
        "mouth_curve": 0.0,
        "mouth_openness": 0.6,
        "eyebrow_angle": 0.0,
        "eyebrow_raise": 0.5,
        "head_tilt": 0.0,
    },
    "sad": {
        "eye_openness": 0.5,
        "mouth_curve": -0.4,
        "mouth_openness": 0.0,
        "eyebrow_angle": -0.3,
        "eyebrow_raise": -0.1,
        "head_tilt": -0.05,
    },
    "listening": {
        "eye_openness": 0.85,
        "mouth_curve": 0.05,
        "mouth_openness": 0.0,
        "eyebrow_angle": 0.0,
        "eyebrow_raise": 0.15,
        "head_tilt": 0.08,
    },
}


class FaceRenderer(QObject):
    """Holds animatable face parameters and draws the face with QPainter."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        # Animatable parameters (0.0 - 1.0 range unless noted)
        self._eye_openness = 0.7
        self._mouth_curve = 0.0  # -1 to 1 (frown to smile)
        self._mouth_openness = 0.0  # 0 to 1
        self._eyebrow_angle = 0.0  # -1 to 1
        self._eyebrow_raise = 0.0  # -0.5 to 0.5
        self._head_tilt = 0.0  # -0.5 to 0.5 radians
        self._lip_sync_amount = 0.0  # 0 to 1, driven by audio amplitude

        # Idle animation state
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._do_blink)
        self._blink_timer.start(random.randint(3000, 6000))
        self._blink_phase = 0.0  # 0=open, 1=closed
        self._eye_drift_x = 0.0
        self._eye_drift_y = 0.0
        self._drift_timer = QTimer(self)
        self._drift_timer.timeout.connect(self._update_drift)
        self._drift_timer.start(2000)

        # Colors
        self._face_color = QColor("#4a90d9")
        self._eye_white_color = QColor("#ffffff")
        self._eye_pupil_color = QColor("#1a1a2e")
        self._mouth_color = QColor("#1a1a2e")
        self._blush_color = QColor(255, 150, 150, 60)

    # --- Qt Properties for QPropertyAnimation ---

    @pyqtProperty(float)
    def eye_openness(self) -> float:
        return self._eye_openness

    @eye_openness.setter
    def eye_openness(self, val: float) -> None:
        self._eye_openness = val

    @pyqtProperty(float)
    def mouth_curve(self) -> float:
        return self._mouth_curve

    @mouth_curve.setter
    def mouth_curve(self, val: float) -> None:
        self._mouth_curve = val

    @pyqtProperty(float)
    def mouth_openness(self) -> float:
        return self._mouth_openness

    @mouth_openness.setter
    def mouth_openness(self, val: float) -> None:
        self._mouth_openness = val

    @pyqtProperty(float)
    def eyebrow_angle(self) -> float:
        return self._eyebrow_angle

    @eyebrow_angle.setter
    def eyebrow_angle(self, val: float) -> None:
        self._eyebrow_angle = val

    @pyqtProperty(float)
    def eyebrow_raise(self) -> float:
        return self._eyebrow_raise

    @eyebrow_raise.setter
    def eyebrow_raise(self, val: float) -> None:
        self._eyebrow_raise = val

    @pyqtProperty(float)
    def head_tilt(self) -> float:
        return self._head_tilt

    @head_tilt.setter
    def head_tilt(self, val: float) -> None:
        self._head_tilt = val

    @pyqtProperty(float)
    def lip_sync_amount(self) -> float:
        return self._lip_sync_amount

    @lip_sync_amount.setter
    def lip_sync_amount(self, val: float) -> None:
        self._lip_sync_amount = val

    # --- Drawing ---

    def draw(self, painter: QPainter, rect: QRectF) -> None:
        """Draw the face within the given rectangle."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx = rect.center().x()
        cy = rect.center().y()
        size = min(rect.width(), rect.height()) * 0.85
        half = size / 2

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self._head_tilt))

        self._draw_head(painter, half)
        self._draw_eyes(painter, half)
        self._draw_eyebrows(painter, half)
        self._draw_mouth(painter, half)

        painter.restore()

    def _draw_head(self, painter: QPainter, half: float) -> None:
        """Draw the head as a rounded rectangle with gradient."""
        gradient = QLinearGradient(0, -half, 0, half)
        gradient.setColorAt(0.0, self._face_color.lighter(120))
        gradient.setColorAt(1.0, self._face_color.darker(110))

        painter.setPen(QPen(self._face_color.darker(140), 2))
        painter.setBrush(QBrush(gradient))

        head_rect = QRectF(-half * 0.75, -half * 0.85, half * 1.5, half * 1.7)
        painter.drawRoundedRect(head_rect, half * 0.35, half * 0.4)

        # Blush dots
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._blush_color)
        blush_r = half * 0.12
        painter.drawEllipse(QPointF(-half * 0.45, half * 0.15), blush_r, blush_r * 0.7)
        painter.drawEllipse(QPointF(half * 0.45, half * 0.15), blush_r, blush_r * 0.7)

    def _draw_eyes(self, painter: QPainter, half: float) -> None:
        """Draw both eyes with blink and drift animation."""
        effective_openness = self._eye_openness * (1.0 - self._blink_phase)
        eye_h = half * 0.22 * max(effective_openness, 0.05)
        eye_w = half * 0.2

        for side in (-1, 1):
            ex = side * half * 0.3 + self._eye_drift_x * half * 0.05
            ey = -half * 0.18 + self._eye_drift_y * half * 0.03

            # Eye white
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._eye_white_color)
            painter.drawEllipse(QPointF(ex, ey), eye_w, eye_h)

            # Pupil (only if eye is sufficiently open)
            if effective_openness > 0.15:
                pupil_r = eye_w * 0.45
                px = ex + self._eye_drift_x * half * 0.03
                py = ey + self._eye_drift_y * half * 0.02
                painter.setBrush(self._eye_pupil_color)
                painter.drawEllipse(QPointF(px, py), pupil_r, pupil_r * 0.9)

                # Highlight
                painter.setBrush(QColor(255, 255, 255, 200))
                hl_r = pupil_r * 0.3
                painter.drawEllipse(
                    QPointF(px - pupil_r * 0.25, py - pupil_r * 0.25), hl_r, hl_r
                )

    def _draw_eyebrows(self, painter: QPainter, half: float) -> None:
        """Draw eyebrows as arcs above the eyes."""
        pen = QPen(self._face_color.darker(180), half * 0.04, Qt.PenStyle.SolidLine)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        brow_y_base = -half * 0.42 - self._eyebrow_raise * half * 0.15

        for side in (-1, 1):
            bx = side * half * 0.3
            angle_offset = self._eyebrow_angle * side * half * 0.08

            path = QPainterPath()
            path.moveTo(bx - side * half * 0.15, brow_y_base + angle_offset)
            path.quadTo(
                bx,
                brow_y_base - half * 0.06 - angle_offset * 0.5,
                bx + side * half * 0.15,
                brow_y_base - angle_offset,
            )
            painter.drawPath(path)

    def _draw_mouth(self, painter: QPainter, half: float) -> None:
        """Draw the mouth as a bezier curve / open shape."""
        mouth_y = half * 0.35
        mouth_w = half * 0.3

        # Lip sync overrides openness during TTS
        openness = max(self._mouth_openness, self._lip_sync_amount * 0.5)

        if openness > 0.05:
            # Open mouth (elliptical opening)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._mouth_color)

            open_h = half * 0.12 * openness
            painter.drawEllipse(QPointF(0, mouth_y), mouth_w * 0.7, open_h)

            # Lip line on top (smile/frown)
            pen = QPen(self._face_color.darker(160), half * 0.025)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)

            path = QPainterPath()
            path.moveTo(-mouth_w, mouth_y - open_h * 0.3)
            curve_offset = self._mouth_curve * half * 0.08
            path.quadTo(0, mouth_y - open_h * 0.3 - curve_offset, mouth_w, mouth_y - open_h * 0.3)
            painter.drawPath(path)
        else:
            # Closed mouth - just a curve
            pen = QPen(self._face_color.darker(160), half * 0.03)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)

            path = QPainterPath()
            path.moveTo(-mouth_w, mouth_y)
            curve_y = mouth_y - self._mouth_curve * half * 0.12
            path.quadTo(0, curve_y, mouth_w, mouth_y)
            painter.drawPath(path)

    # --- Idle animations ---

    def _do_blink(self) -> None:
        """Trigger a blink animation."""
        self._blink_phase = 1.0
        # Unblink after a short delay
        QTimer.singleShot(120, self._unblink)
        # Schedule next blink
        self._blink_timer.setInterval(random.randint(3000, 6000))

    def _unblink(self) -> None:
        self._blink_phase = 0.0

    def _update_drift(self) -> None:
        """Subtly move eye gaze direction."""
        self._eye_drift_x = random.uniform(-1, 1)
        self._eye_drift_y = random.uniform(-0.5, 0.5)
        self._drift_timer.setInterval(random.randint(1500, 4000))
