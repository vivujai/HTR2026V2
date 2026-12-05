"""Thin LLM wrappers (Gemini, Claude). JSON helpers return None when no key is set or the call fails, so callers fall back."""
from __future__ import annotations

import base64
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


# ---------------- Claude ----------------
_claude = None
# Server-side refusal fallback: if the main model declines, the API retries on a fallback model.
_FALLBACK = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}


def claude_enabled() -> bool:
    return bool(config.ANTHROPIC_API_KEY)


def _get_claude():
    global _claude
    if _claude is None:
        import anthropic

        _claude = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _claude


def claude_stream(system: str, messages: list[dict]) -> Iterator[str]:
    """Yields reply text as it arrives. Raises on API errors so the caller can fall back."""
    with _get_claude().beta.messages.stream(
        model=config.ANTHROPIC_MODEL, max_tokens=16000, system=system, messages=messages,
        output_config={"effort": "low"}, **_FALLBACK,
    ) as stream:
        yield from stream.text_stream
        if stream.get_final_message().stop_reason == "refusal":
            yield "\n\nI can't help with that one. Ask me about sustainable swaps for your shopping trip."


CLAUDE_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def claude_json(prompt: str, image: bytes | None = None, mime_type: str = "image/jpeg"):
    """One-shot JSON answer from Claude, or None (no key, API error, bad JSON) so callers fall back."""
    if not claude_enabled() or (image is not None and mime_type not in CLAUDE_IMAGE_TYPES):
        return None
    content: list[dict] = [{"type": "text", "text": prompt + "\nReply with the JSON object only."}]
    if image is not None:
        content.insert(0, {"type": "image", "source": {"type": "base64", "media_type": mime_type,
                                                        "data": base64.b64encode(image).decode()}})
    try:
        msg = _get_claude().beta.messages.create(
            model=config.ANTHROPIC_MODEL, max_tokens=16000, output_config={"effort": "low"},
            messages=[{"role": "user", "content": content}], **_FALLBACK,
        )
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(text)
    except Exception as e:
        log.warning("Claude call failed (%s); using fallback", e)
        return None
