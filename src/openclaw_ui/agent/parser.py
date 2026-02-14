"""Parse UI directives from agent response streams.

Directives are embedded as fenced code blocks with the `ui` language tag:

    ```ui
    {"action": "expression", "value": "happy"}
    ```

The parser accumulates streaming text chunks, extracts complete directive
blocks, and returns the visible text (everything outside directive blocks).

As a fallback, the parser also recognizes the ``[pi-ui] {...}`` format that
some LLMs produce when they don't follow the fenced-block instructions exactly.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParseResult:
    """Result of parsing a chunk of streaming text."""

    visible_text: str = ""
    directives: list[dict[str, Any]] = field(default_factory=list)


# Primary: matches a complete ```ui ... ``` block (flexible whitespace)
_DIRECTIVE_PATTERN = re.compile(
    r"```ui\s*\n?(.*?)\s*```",
    re.DOTALL,
)

# Fallback: matches [pi-ui] { ... } on a single line
_FALLBACK_PATTERN = re.compile(
    r"\[pi-ui\]\s*(\{.*?\})",
    re.DOTALL,
)


def _normalize_directive(raw: dict[str, Any]) -> dict[str, Any] | None:
    """Normalize a parsed JSON dict into the canonical directive format.

    Handles shorthand forms like ``{"expression": "happy"}`` and converts
    them to ``{"action": "expression", "value": "happy"}``.
    """
    if "action" in raw:
        return raw  # already canonical

    # Shorthand: {"expression": "happy"} → {"action": "expression", "value": "happy"}
    for key in ("expression", "show_webpage", "show_image", "show_video",
                "show_text", "clear_artifact"):
        if key in raw:
            normalized: dict[str, Any] = {"action": key}
            value = raw[key]
            if isinstance(value, str) and value:
                normalized["value"] = value
            # Copy any other keys (url, title, content, etc.)
            for k, v in raw.items():
                if k != key:
                    normalized[k] = v
            return normalized

    return None  # unrecognized


def _try_parse_json(json_str: str) -> dict[str, Any] | None:
    """Try to parse and normalize a JSON directive string."""
    try:
        raw = json.loads(json_str.strip())
        if isinstance(raw, dict):
            return _normalize_directive(raw)
    except (json.JSONDecodeError, TypeError):
        pass
    return None


def parse_directives(text: str) -> ParseResult:
    """Parse all UI directives from a complete response text.

    Returns visible text (with directive blocks stripped) and
    a list of parsed directive dicts.
    """
    directives: list[dict[str, Any]] = []
    visible = text

    # Primary pattern: ```ui ... ```
    for match in _DIRECTIVE_PATTERN.finditer(text):
        directive = _try_parse_json(match.group(1))
        if directive is not None:
            directives.append(directive)

    visible = _DIRECTIVE_PATTERN.sub("", visible)

    # Fallback pattern: [pi-ui] { ... }
    for match in _FALLBACK_PATTERN.finditer(visible):
        directive = _try_parse_json(match.group(1))
        if directive is not None:
            directives.append(directive)

    visible = _FALLBACK_PATTERN.sub("", visible)

    # Clean up whitespace
    visible = visible.strip()
    visible = re.sub(r"\n{3,}", "\n\n", visible)

    return ParseResult(visible_text=visible, directives=directives)


class StreamingDirectiveParser:
    """Incrementally parse directives from a stream of text chunks.

    Accumulates text as chunks arrive. When a complete directive block
    is detected, it's extracted and emitted. Visible text is emitted
    as soon as it's known to not be part of a directive block.
    """

    def __init__(self) -> None:
        self._buffer = ""
        self._emitted_visible = 0  # how much visible text we've already emitted

    def feed(self, chunk: str) -> ParseResult:
        """Feed a new text chunk and return any new visible text and directives."""
        self._buffer += chunk
        directives: list[dict[str, Any]] = []

        # Extract all complete directive blocks (primary pattern)
        while True:
            match = _DIRECTIVE_PATTERN.search(self._buffer)
            if not match:
                break

            directive = _try_parse_json(match.group(1))
            if directive is not None:
                directives.append(directive)

            # Remove the directive block from the buffer
            self._buffer = self._buffer[: match.start()] + self._buffer[match.end() :]
            # Adjust emitted pointer if the removed block was before it
            if match.start() < self._emitted_visible:
                removed_len = match.end() - match.start()
                self._emitted_visible = max(match.start(), self._emitted_visible - removed_len)

        # Extract fallback [pi-ui] directives
        while True:
            match = _FALLBACK_PATTERN.search(self._buffer)
            if not match:
                break

            directive = _try_parse_json(match.group(1))
            if directive is not None:
                directives.append(directive)

            self._buffer = self._buffer[: match.start()] + self._buffer[match.end() :]
            if match.start() < self._emitted_visible:
                removed_len = match.end() - match.start()
                self._emitted_visible = max(match.start(), self._emitted_visible - removed_len)

        # Determine safe visible text to emit.
        # Hold back if we see a partial opening that could become a directive.
        safe_end = len(self._buffer)

        # Check for partial ```ui opening
        backtick_pos = self._buffer.find("```", self._emitted_visible)
        if backtick_pos != -1:
            safe_end = min(safe_end, backtick_pos)

        # Check for partial [pi-ui] opening
        bracket_pos = self._buffer.find("[pi-ui]", self._emitted_visible)
        if bracket_pos != -1:
            safe_end = min(safe_end, bracket_pos)
        # Also check partial "[pi-" that could become "[pi-ui]"
        for partial in ("[pi-ui", "[pi-u", "[pi-", "[pi"):
            pp = self._buffer.find(partial, self._emitted_visible)
            if pp != -1 and pp + len(partial) == len(self._buffer):
                safe_end = min(safe_end, pp)
                break

        new_visible = self._buffer[self._emitted_visible : safe_end]
        self._emitted_visible = safe_end

        return ParseResult(visible_text=new_visible, directives=directives)

    def flush(self) -> ParseResult:
        """Flush any remaining buffered text as visible text.

        Call this when the stream ends to emit any held-back text.
        """
        remaining = self._buffer[self._emitted_visible :]
        self._emitted_visible = len(self._buffer)
        return ParseResult(visible_text=remaining, directives=[])

    def reset(self) -> None:
        """Reset parser state for a new response."""
        self._buffer = ""
        self._emitted_visible = 0

