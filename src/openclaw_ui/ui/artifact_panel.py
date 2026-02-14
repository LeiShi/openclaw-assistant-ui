"""Artifact viewer panel.

Displays webpages (QWebEngineView), images (QLabel), video (QWebEngineView),
and formatted text (QTextEdit) based on agent directives.
"""

from __future__ import annotations

import logging
from typing import Any

from PyQt6.QtCore import Qt, QUrl, pyqtSlot
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (
    QLabel,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger(__name__)

# Lazy import WebEngineView since it may not be available on all systems
_WebEngineView = None


def _get_web_engine_class():
    global _WebEngineView
    if _WebEngineView is None:
        try:
            from PyQt6.QtWebEngineWidgets import QWebEngineView

            _WebEngineView = QWebEngineView
            logger.info("QWebEngineView imported successfully")
        except Exception as exc:
            logger.warning(
                "PyQt6-WebEngine not available; webpage/video display disabled. "
                "Error: %s: %s", type(exc).__name__, exc
            )
    return _WebEngineView


class ArtifactPanel(QWidget):
    """Stacked widget that shows different content types based on directives."""

    # Stack indices
    _IDX_EMPTY = 0
    _IDX_WEB = 1
    _IDX_IMAGE = 2
    _IDX_TEXT = 3

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("artifactPanel")
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._stack = QStackedWidget()
        layout.addWidget(self._stack)

        # 0: Empty placeholder
        empty = QLabel("No content")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setStyleSheet("color: #555; font-size: 16px;")
        self._stack.addWidget(empty)

        # 1: Web view (lazy)
        self._web_view: Any = None
        web_placeholder = QLabel("Web view loading...")
        web_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack.addWidget(web_placeholder)

        # 2: Image label
        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setScaledContents(False)
        self._stack.addWidget(self._image_label)

        # 3: Text display
        self._text_edit = QTextEdit()
        self._text_edit.setReadOnly(True)
        self._text_edit.setObjectName("artifactText")
        self._stack.addWidget(self._text_edit)

        self._stack.setCurrentIndex(self._IDX_EMPTY)

    def _ensure_web_view(self) -> Any:
        """Lazily create the web engine view."""
        if self._web_view is not None:
            return self._web_view

        WebClass = _get_web_engine_class()
        if WebClass is None:
            logger.warning("Cannot create web view — QWebEngineView unavailable")
            return None

        self._web_view = WebClass()
        # Replace the placeholder at index 1
        old = self._stack.widget(self._IDX_WEB)
        self._stack.removeWidget(old)
        old.deleteLater()
        self._stack.insertWidget(self._IDX_WEB, self._web_view)
        logger.info("QWebEngineView created successfully")
        return self._web_view

    @pyqtSlot(dict)
    def handle_directive(self, directive: dict[str, Any]) -> None:
        """Process a UI directive to show/clear content."""
        action = directive.get("action", "")
        logger.info("Artifact directive: %s", directive)

        if action == "show_webpage":
            self._show_webpage(directive.get("url", ""))
        elif action == "show_image":
            self._show_image(directive)
        elif action == "show_video":
            self._show_video(directive.get("url", ""))
        elif action == "show_text":
            self._show_text(
                directive.get("content", ""), directive.get("title", "")
            )
        elif action == "clear_artifact":
            self.clear()

    def _show_webpage(self, url: str) -> None:
        # Normalize URL: add scheme if missing
        if url and not url.startswith(("http://", "https://", "file://")):
            url = "https://" + url
            logger.info("Normalized URL to: %s", url)

        web = self._ensure_web_view()
        if web is None:
            logger.error("QWebEngineView not available; cannot show %s", url)
            self._show_text(f"Cannot display webpage: {url}\n\n"
                            "Install the required system library:\n"
                            "  sudo apt install libnss3", "Webpage")
            return
        logger.info("Loading webpage: %s", url)
        web.setUrl(QUrl(url))
        self._stack.setCurrentIndex(self._IDX_WEB)

    def _show_image(self, directive: dict[str, Any]) -> None:
        url = directive.get("url")
        if url:
            # For URL-based images, use web view as a simple loader
            web = self._ensure_web_view()
            if web is not None:
                html = f'<html><body style="margin:0;background:#1a1a2e;display:flex;align-items:center;justify-content:center;height:100vh"><img src="{url}" style="max-width:100%;max-height:100%;object-fit:contain"/></body></html>'
                web.setHtml(html)
                self._stack.setCurrentIndex(self._IDX_WEB)
                return

        base64_data = directive.get("base64")
        if base64_data:
            import base64 as b64

            data = b64.b64decode(base64_data)
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            self._image_label.setPixmap(
                pixmap.scaled(
                    self._image_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self._stack.setCurrentIndex(self._IDX_IMAGE)

    def _show_video(self, url: str) -> None:
        web = self._ensure_web_view()
        if web is None:
            self._show_text(f"Cannot display video: {url}", "Video")
            return
        html = f"""<html><body style="margin:0;background:#1a1a2e;display:flex;align-items:center;justify-content:center;height:100vh">
        <video src="{url}" controls autoplay style="max-width:100%;max-height:100%"></video>
        </body></html>"""
        web.setHtml(html)
        self._stack.setCurrentIndex(self._IDX_WEB)

    def _show_text(self, content: str, title: str = "") -> None:
        header = f"<h2 style='color:#5b9bd5'>{title}</h2>" if title else ""
        self._text_edit.setHtml(
            f"<div style='color:#e0e0e0;font-family:monospace;padding:12px'>"
            f"{header}<pre style='white-space:pre-wrap'>{content}</pre></div>"
        )
        self._stack.setCurrentIndex(self._IDX_TEXT)

    @pyqtSlot()
    def clear(self) -> None:
        """Clear the artifact panel."""
        self._stack.setCurrentIndex(self._IDX_EMPTY)
        if self._web_view is not None:
            self._web_view.setUrl(QUrl("about:blank"))
