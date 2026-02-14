"""Tests for the agent client."""

from unittest.mock import MagicMock, patch

from openclaw_ui.agent.client import AgentClient, _extract_delta
from openclaw_ui.config import AgentConfig


class TestExtractDelta:
    def test_normal_delta(self):
        data = {"choices": [{"delta": {"content": "Hello"}}]}
        assert _extract_delta(data) == "Hello"

    def test_empty_choices(self):
        data = {"choices": []}
        assert _extract_delta(data) is None

    def test_no_content(self):
        data = {"choices": [{"delta": {}}]}
        assert _extract_delta(data) is None

    def test_no_delta(self):
        data = {"choices": [{}]}
        assert _extract_delta(data) is None

    def test_malformed_data(self):
        assert _extract_delta({}) is None
        assert _extract_delta({"choices": None}) is None


class TestAgentClientInit:
    def test_headers_with_token(self):
        config = AgentConfig(
            gateway_url="http://localhost:18789",
            token="test-token",
            agent_id="main",
        )
        client = AgentClient(config)
        assert client._headers["Authorization"] == "Bearer test-token"
        assert client._headers["x-openclaw-agent-id"] == "main"

    def test_headers_without_token(self):
        config = AgentConfig(
            gateway_url="http://localhost:18789",
            token="",
            agent_id="main",
        )
        client = AgentClient(config)
        assert "Authorization" not in client._headers

    def test_url_normalization(self):
        config = AgentConfig(gateway_url="http://host:8080/")
        client = AgentClient(config)
        assert client._base_url == "http://host:8080"
