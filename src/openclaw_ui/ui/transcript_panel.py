"""Scrolling chat transcript panel.

Displays user messages (blue), agent responses (white), and
live partial transcription (gray italic).
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import QTextEdit, QVBoxLayout, QWidget


class TranscriptPanel(QWidget):
    """Chat transcript with auto-scrolling and message styling."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._setup_ui()
        self._partial_start: int | None = None  # cursor pos where partial text begins

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._text_edit = QTextEdit()
        self._text_edit.setReadOnly(True)
        self._text_edit.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._text_edit.setObjectName("transcriptText")
        layout.addWidget(self._text_edit)

    @pyqtSlot(str)
    def add_user_message(self, text: str) -> None:
        """Add a user message to the transcript."""
        self._clear_partial()
        self._append_message("You", text, QColor("#5b9bd5"))

    @pyqtSlot(str)
    def add_agent_message(self, text: str) -> None:
        """Add a complete agent message to the transcript."""
        self._clear_partial()
        self._append_message("Assistant", text, QColor("#e0e0e0"))

    @pyqtSlot(str)
    def update_partial(self, text: str) -> None:
        """Update the live partial transcription text (gray italic)."""
        self._clear_partial()

        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self._partial_start = cursor.position()

        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#888888"))
        fmt.setFontItalic(True)

        cursor.insertText(f"\n{text}", fmt)
        self._auto_scroll()

    @pyqtSlot(str)
    def append_agent_chunk(self, chunk: str) -> None:
        """Append a streaming chunk to the current agent response."""
        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#e0e0e0"))

        # If this is the first chunk after user message, add header
        if not hasattr(self, "_streaming") or not self._streaming:
            self._streaming = True
            self._clear_partial()
            header_fmt = QTextCharFormat()
            header_fmt.setForeground(QColor("#a0a0a0"))
            header_fmt.setFontWeight(700)
            cursor.insertText("\nAssistant: ", header_fmt)

        cursor.insertText(chunk, fmt)
        self._auto_scroll()

    def finish_agent_stream(self) -> None:
        """Mark the end of a streaming agent response."""
        self._streaming = False
        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText("\n")

    def _append_message(self, sender: str, text: str, color: QColor) -> None:
        """Append a formatted message block."""
        cursor = self._text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        # Sender label
        header_fmt = QTextCharFormat()
        header_fmt.setForeground(QColor("#a0a0a0"))
        header_fmt.setFontWeight(700)
        cursor.insertText(f"\n{sender}: ", header_fmt)

        # Message body
        body_fmt = QTextCharFormat()
        body_fmt.setForeground(color)
        cursor.insertText(text + "\n", body_fmt)

        self._auto_scroll()

    def _clear_partial(self) -> None:
        """Remove any partial transcription text."""
        if self._partial_start is not None:
            cursor = self._text_edit.textCursor()
            cursor.setPosition(self._partial_start)
            cursor.movePosition(
                QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor
            )
            cursor.removeSelectedText()
            self._partial_start = None

    def _auto_scroll(self) -> None:
        """Scroll to the bottom of the transcript."""
        scrollbar = self._text_edit.verticalScrollBar()
        if scrollbar:
            scrollbar.setValue(scrollbar.maximum())
