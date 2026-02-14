"""Entry point for the OpenClaw Assistant UI."""

from __future__ import annotations

import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from openclaw_ui.config import load_config

LOG_DIR = Path.home() / ".openclaw-ui"
LOG_FILE = LOG_DIR / "openclaw-ui.log"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _setup_logging(debug: bool = False) -> None:
    """Configure application-wide logging.

    Always writes to a rotating log file at ~/.openclaw-ui/openclaw-ui.log.
    In debug mode, also logs to stderr at DEBUG level.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger("openclaw_ui")
    root.setLevel(logging.DEBUG)

    # File handler — always on, DEBUG level, rotating 5 MB × 3 backups
    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))
    root.addHandler(file_handler)

    # Stderr handler — only in debug mode
    if debug:
        stderr_handler = logging.StreamHandler(sys.stderr)
        stderr_handler.setLevel(logging.DEBUG)
        stderr_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))
        root.addHandler(stderr_handler)

    root.info("Logging initialized (debug=%s, log_file=%s)", debug, LOG_FILE)


def main() -> None:
    """Launch the OpenClaw Assistant UI application."""
    parser = argparse.ArgumentParser(description="OpenClaw Assistant UI")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug output to stderr in addition to the log file",
    )
    args = parser.parse_args()

    _setup_logging(debug=args.debug)

    config = load_config()

    # Import Qt after config so we can set attributes before QApplication
    from openclaw_ui.app import create_app

    app, window = create_app(config)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
