"""Tests for the UI directive parser."""

from openclaw_ui.agent.parser import StreamingDirectiveParser, parse_directives


class TestParseDirectives:
    def test_no_directives(self):
        result = parse_directives("Hello, how can I help you?")
        assert result.visible_text == "Hello, how can I help you?"
        assert result.directives == []

    def test_single_expression_directive(self):
        text = 'Hello!\n\n```ui\n{"action": "expression", "value": "happy"}\n```\n\nHow are you?'
        result = parse_directives(text)
        assert "Hello!" in result.visible_text
        assert "How are you?" in result.visible_text
        assert "```ui" not in result.visible_text
        assert len(result.directives) == 1
        assert result.directives[0]["action"] == "expression"
        assert result.directives[0]["value"] == "happy"

    def test_multiple_directives(self):
        text = (
            "Let me show you.\n\n"
            '```ui\n{"action": "expression", "value": "happy"}\n```\n\n'
            '```ui\n{"action": "show_webpage", "url": "https://example.com"}\n```'
        )
        result = parse_directives(text)
        assert len(result.directives) == 2
        assert result.directives[0]["action"] == "expression"
        assert result.directives[1]["action"] == "show_webpage"
        assert result.directives[1]["url"] == "https://example.com"
        assert "Let me show you." in result.visible_text

    def test_invalid_json_ignored(self):
        text = "Hello\n\n```ui\nnot valid json\n```\n\nWorld"
        result = parse_directives(text)
        assert result.visible_text == "Hello\n\nWorld"
        assert result.directives == []

    def test_missing_action_ignored(self):
        text = '```ui\n{"value": "happy"}\n```'
        result = parse_directives(text)
        assert result.directives == []

    def test_clear_artifact(self):
        text = 'Done.\n\n```ui\n{"action": "clear_artifact"}\n```'
        result = parse_directives(text)
        assert result.directives[0]["action"] == "clear_artifact"
        assert "Done." in result.visible_text


class TestStreamingDirectiveParser:
    def test_complete_directive_in_chunks(self):
        parser = StreamingDirectiveParser()

        r1 = parser.feed("Hello! ")
        assert r1.visible_text == "Hello! "
        assert r1.directives == []

        r2 = parser.feed("```ui\n")
        # Should hold back since we're in a potential directive
        assert r2.directives == []

        r3 = parser.feed('{"action": "expression", "value": "happy"}\n```')
        assert len(r3.directives) == 1
        assert r3.directives[0]["action"] == "expression"

        r4 = parser.feed(" More text")
        assert "More text" in r4.visible_text

    def test_flush_emits_remaining(self):
        parser = StreamingDirectiveParser()
        parser.feed("Hello")
        result = parser.flush()
        # flush should return any text not yet emitted
        assert isinstance(result.visible_text, str)

    def test_reset_clears_state(self):
        parser = StreamingDirectiveParser()
        parser.feed("Some text")
        parser.reset()
        r = parser.feed("Fresh start")
        assert "Fresh start" in r.visible_text

    def test_text_only_stream(self):
        parser = StreamingDirectiveParser()
        r1 = parser.feed("Hello ")
        r2 = parser.feed("world!")
        assert r1.visible_text + r2.visible_text == "Hello world!"
        assert r1.directives == []
        assert r2.directives == []


class TestFallbackDirectiveFormat:
    """Tests for the [pi-ui] fallback format."""

    def test_fallback_inline_expression(self):
        text = 'Hello!\n\n[pi-ui] {"action": "expression", "value": "happy"}'
        result = parse_directives(text)
        assert "Hello!" in result.visible_text
        assert "[pi-ui]" not in result.visible_text
        assert len(result.directives) == 1
        assert result.directives[0]["action"] == "expression"
        assert result.directives[0]["value"] == "happy"

    def test_fallback_shorthand_expression(self):
        """LLM outputs {"expression": "happy"} instead of canonical form."""
        text = 'Hello!\n\n[pi-ui] {"expression": "happy"}'
        result = parse_directives(text)
        assert "Hello!" in result.visible_text
        assert len(result.directives) == 1
        assert result.directives[0]["action"] == "expression"
        assert result.directives[0]["value"] == "happy"

    def test_fallback_with_extra_whitespace(self):
        text = 'Hello!\n\n[pi-ui]   { "expression": "happy" }  '
        result = parse_directives(text)
        assert len(result.directives) == 1
        assert result.directives[0]["action"] == "expression"

    def test_streaming_fallback(self):
        parser = StreamingDirectiveParser()
        r1 = parser.feed("Hello! ")
        assert "Hello!" in r1.visible_text
        r2 = parser.feed('[pi-ui] {"action": "expression", "value": "happy"}')
        assert len(r2.directives) == 1
        assert r2.directives[0]["action"] == "expression"
        assert "[pi-ui]" not in r2.visible_text

    def test_flexible_fenced_no_newline_before_close(self):
        """Handles ```ui content``` without newline before closing backticks."""
        text = '```ui\n{"action": "expression", "value": "happy"}```'
        result = parse_directives(text)
        assert len(result.directives) == 1
        assert result.directives[0]["action"] == "expression"

