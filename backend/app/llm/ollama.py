"""Ollama HTTP API adapter.

Talks to the local Ollama server. No paid API keys are required.
All requests use httpx with timeouts so a dead server never hangs the app.
"""

from __future__ import annotations

import contextvars
from contextlib import contextmanager
from threading import BoundedSemaphore
import time
from typing import Any
from typing import Iterator

import httpx

from app.core.config import settings


class OllamaError(Exception):
    """Raised when an Ollama request fails."""


_active_call_counter: contextvars.ContextVar[list[int] | None] = contextvars.ContextVar(
    "forgeai_ollama_call_counter", default=None
)
_request_slots = BoundedSemaphore(max(1, settings.ollama_max_concurrent_requests))


@contextmanager
def track_ollama_calls() -> Iterator[list[int]]:
    """Count model calls made by the current evaluation case."""
    counter = [0]
    token = _active_call_counter.set(counter)
    try:
        yield counter
    finally:
        _active_call_counter.reset(token)


class OllamaClient:
    """Thin client around the Ollama REST API."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_request_timeout

    # ------------------------------------------------------------------ utils
    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def _get(self, path: str) -> Any:
        try:
            with self._client() as client:
                resp = client.get(path)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as exc:
            raise OllamaError(f"Ollama {path} returned {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            # Avoid bubbling transport details (including a configured URL) into
            # API errors; callers can safely expose the short adapter message.
            raise OllamaError(f"Ollama {path} request failed") from exc

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        attempts = max(0, min(1, settings.ollama_connect_retries)) + 1
        for attempt in range(attempts):
            try:
                with self._client() as client:
                    resp = client.post(path, json=payload)
                    resp.raise_for_status()
                    return resp.json()
            except httpx.HTTPStatusError as exc:
                raise OllamaError(f"Ollama {path} returned {exc.response.status_code}") from exc
            except httpx.HTTPError as exc:
                # Retry only failures that indicate a request was not established.
                # Never retry read timeouts: Ollama may still be computing, and a
                # duplicate generation would waste resources. Either path remains
                # an evaluation failure if no usable result is returned.
                retryable = isinstance(
                    exc, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)
                )
                if not retryable or attempt + 1 >= attempts:
                    raise OllamaError(f"Ollama {path} request failed") from exc
                time.sleep(0.2 * (attempt + 1))
        raise OllamaError(f"Ollama {path} request failed")

    # ------------------------------------------------------------------ status
    def is_available(self) -> bool:
        """Return True if the Ollama server is reachable."""
        try:
            self._get("/api/tags")
            return True
        except (OllamaError, httpx.HTTPError, httpx.ConnectError):
            return False

    def list_models(self) -> list[dict[str, Any]]:
        """Return the list of installed models from Ollama."""
        data = self._get("/api/tags")
        return data.get("models", [])

    def get_model_info(self, model: str) -> dict[str, Any]:
        """Return details about a specific model (family, context length, ...)."""
        return self._post("/api/show", {"model": model})

    def current_model_info(self) -> dict[str, Any]:
        return self.get_model_info(self.model)

    # -------------------------------------------------------------- completion
    def generate(
        self,
        prompt: str,
        *,
        model: str | None = None,
        format: str | dict | None = None,
        num_predict: int | None = None,
    ) -> str:
        """Simple text completion. Returns the generated string."""
        payload = {
            "model": model or self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": settings.ollama_temperature,
                **({"num_predict": num_predict} if num_predict is not None else {}),
            },
        }
        if format is not None:
            payload["format"] = format
        data = self._post("/api/generate", payload)
        return data.get("response", "")

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        num_predict: int | None = None,
    ) -> dict[str, Any]:
        """Chat completion. Returns the full message object (may include tool_calls)."""
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": settings.ollama_temperature,
                **({"num_predict": num_predict} if num_predict is not None else {}),
            },
        }
        if tools:
            payload["tools"] = tools
        counter = _active_call_counter.get()
        if counter is not None:
            counter[0] += 1
        # Ollama is commonly CPU-bound locally. Bound inference concurrency
        # across runtime and judge calls to avoid saturating the local server.
        with _request_slots:
            data = self._post("/api/chat", payload)
        return data.get("message", {})


# Module-level singleton used by the rest of the app.
ollama_client = OllamaClient()
