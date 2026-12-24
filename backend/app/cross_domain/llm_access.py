"""Choosing an LLM key and calling the provider, shared by the critic and the radar."""

import json
import os
import re
from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import settings


def resolve_llm(provider: Optional[str], visitor_key: Optional[str]) -> Optional[Tuple[str, str]]:
    """
    Return (provider, api_key), or None for deterministic mode.

    The server's own keys are used only when ALLOW_SERVER_LLM_KEYS is on, because
    the API has no login and any visitor could otherwise spend them.
    """
    provider = (provider or "").strip().lower()
    if provider == "none":
        return None
    if provider in ("gemini", "openai") and visitor_key:
        return provider, visitor_key
    if not settings.ALLOW_SERVER_LLM_KEYS:
        return None

    server_keys = {"gemini": os.getenv("GEMINI_API_KEY"), "openai": os.getenv("OPENAI_API_KEY")}
    for candidate in (provider, "gemini", "openai"):
        if server_keys.get(candidate):
            return candidate, server_keys[candidate]
    return None


async def complete_json(
    provider: str,
    api_key: str,
    prompt: str,
    temperature: float,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Send one prompt and parse the JSON reply. Raises on any HTTP or parse failure."""
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        if provider == "gemini":
            # Key goes in a header: httpx errors include the URL and are logged.
            resp = await client.post(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                headers={"x-goog-api-key": api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
                },
            )
            resp.raise_for_status()
            raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        else:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
    # Strip markdown fences if present
    return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip()))
