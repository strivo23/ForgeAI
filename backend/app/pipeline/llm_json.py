"""Helper to get structured JSON output from the LLM.

Small local models sometimes wrap JSON in markdown fences or add prose. This
module normalizes the response before parsing.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.llm.ollama import OllamaError, ollama_client


def _extract_json(text: str) -> str | None:
    """Pull the first JSON object/array out of a possibly noisy LLM response."""
    # Strip markdown code fences.
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = text.replace("```", "").strip()
    # Find the first balanced { ... } or [ ... ].
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start == -1:
            continue
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_string:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
            else:
                if ch == '"':
                    in_string = True
                elif ch == opener:
                    depth += 1
                elif ch == closer:
                    depth -= 1
                    if depth == 0:
                        return text[start : i + 1]
    return None


def llm_json(
    prompt: str, *, model: str | None = None, num_predict: int | None = 512
) -> Any:
    """Ask the LLM for JSON and parse it. Raises ValueError on parse failure."""
    try:
        raw = ollama_client.generate(
            prompt, model=model, format="json", num_predict=num_predict
        )
    except OllamaError as exc:
        raise ValueError(f"LLM request failed: {exc}") from exc

    snippet = _extract_json(raw)
    if snippet is None:
        raise ValueError(f"LLM did not return JSON. Raw: {raw[:300]}")
    try:
        return json.loads(snippet)
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM returned invalid JSON: {exc}. Snippet: {snippet[:300]}") from exc
