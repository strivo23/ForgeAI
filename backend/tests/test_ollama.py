"""Ollama adapter timeout handling must be bounded and safe to expose."""
from __future__ import annotations

from unittest.mock import Mock

import httpx
import pytest

from app.llm.ollama import OllamaClient, OllamaError


def test_read_timeout_becomes_safe_ollama_error() -> None:
    client = OllamaClient(base_url="https://user:secret@example.invalid/private", timeout=0.01)
    fake_http = Mock()
    fake_http.__enter__ = Mock(return_value=fake_http)
    fake_http.__exit__ = Mock(return_value=False)
    fake_http.get.side_effect = httpx.ReadTimeout("timeout")
    client._client = lambda: fake_http  # type: ignore[method-assign]
    with pytest.raises(OllamaError, match="Ollama /api/tags request failed") as error:
        client._get("/api/tags")
    assert "secret" not in str(error.value)
    assert "example.invalid" not in str(error.value)


def test_generate_can_request_constrained_json() -> None:
    client = OllamaClient()
    captured: dict = {}

    def post(path: str, payload: dict) -> dict:
        captured.update(path=path, payload=payload)
        return {"response": '{"ok":true}'}

    client._post = post  # type: ignore[method-assign]
    assert client.generate("return JSON", format="json") == '{"ok":true}'
    assert captured["payload"]["format"] == "json"
