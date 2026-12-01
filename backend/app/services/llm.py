"""Thin, provider-agnostic wrapper around the LLM.

Everything in the app talks to `LLMClient`, so switching providers (Gemini, Claude, ...) only
means adding another implementation here.
"""

import json
import logging
import re
from typing import Any, Protocol

from app.config import Settings

log = logging.getLogger(__name__)


class LLMError(Exception):
    """An AI call failed. The message is safe to show to users."""


class LLMUnavailable(LLMError):
    pass


class LLMClient(Protocol):
    def generate_text(
        self, *, task: str, system: str, prompt: str, temperature: float = 0.2, max_output_tokens: int = 4096
    ) -> str: ...

    def generate_json(
        self, *, task: str, system: str, prompt: str, temperature: float = 0.1, max_output_tokens: int = 16384
    ) -> dict[str, Any]: ...


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, tolerating code fences and stray prose."""
    cleaned = _FENCE_RE.sub("", text.strip())
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("The AI returned an unreadable response. Please try again.") from None
        try:
            value = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            raise LLMError("The AI returned an unreadable response. Please try again.") from None
    if not isinstance(value, dict):
        raise LLMError("The AI returned an unexpected response. Please try again.")
    return value


class GeminiClient:
    def __init__(self, api_key: str, model: str, timeout_seconds: int) -> None:
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_seconds * 1000))

    def _generate(
        self, *, task: str, system: str, prompt: str, temperature: float, max_tokens: int, json_mode: bool
    ) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            max_output_tokens=max_tokens,
            response_mime_type="application/json" if json_mode else "text/plain",
        )
        try:
            response = self._client.models.generate_content(model=self._model, contents=prompt, config=config)
        except Exception as exc:  # SDK raises several error types; never leak details to users.
            log.warning("LLM call failed (task=%s): %s", task, type(exc).__name__)
            raise LLMError("The AI service is temporarily unavailable. Please try again in a minute.") from exc
        text = (response.text or "").strip()
        if not text:
            log.warning("LLM returned empty response (task=%s)", task)
            raise LLMError("The AI could not produce a response for this request. Please try again.")
        return text

    def generate_text(self, *, task, system, prompt, temperature=0.2, max_output_tokens=4096) -> str:
        return self._generate(
            task=task,
            system=system,
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_output_tokens,
            json_mode=False,
        )

    def generate_json(self, *, task, system, prompt, temperature=0.1, max_output_tokens=16384) -> dict[str, Any]:
        text = self._generate(
            task=task,
            system=system,
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_output_tokens,
            json_mode=True,
        )
        return parse_json_object(text)


class DisabledLLM:
    """Used when no API key is configured; regex-only features keep working."""

    def _fail(self) -> Any:
        raise LLMUnavailable("AI features are not configured on this server yet.")

    def generate_text(self, **_: Any) -> str:
        return self._fail()

    def generate_json(self, **_: Any) -> dict[str, Any]:
        return self._fail()


def build_llm(settings: Settings) -> LLMClient:
    if not settings.gemini_api_key:
        log.warning("GEMINI_API_KEY is not set: AI features are disabled.")
        return DisabledLLM()
    return GeminiClient(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds)
