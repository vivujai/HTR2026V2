"""Thin Gemini wrapper. JSON helper returns None when no key is set or the call fails, so callers fall back."""
from __future__ import annotations

import json
import logging
from typing import Iterator

from . import config

log = logging.getLogger(__name__)
_client = None


def enabled() -> bool:
    return bool(config.GEMINI_API_KEY)


def _get_client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def gemini_json(prompt: str, image: bytes | None = None, mime_type: str = "image/jpeg"):
    if not enabled():
        return None
    from google.genai import types

    parts: list = [prompt]
    if image is not None:
        parts.insert(0, types.Part.from_bytes(data=image, mime_type=mime_type))
    try:
        resp = _get_client().models.generate_content(
            model=config.GEMINI_MODEL,
            contents=parts,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4),
        )
        return json.loads(resp.text)
    except Exception as e:
        log.warning("Gemini call failed (%s); using fallback", e)
        return None


def gemini_stream(system: str, messages: list[dict]) -> Iterator[str]:
    """Yields reply text as it arrives. Raises on API errors so the caller can fall back."""
    from google.genai import types

    contents = [types.Content(role="model" if m["role"] == "assistant" else "user",
                              parts=[types.Part(text=m["content"])]) for m in messages]
    for chunk in _get_client().models.generate_content_stream(
        model=config.GEMINI_MODEL, contents=contents,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0.4),
    ):
        if chunk.text:
            yield chunk.text
