"""
Gemini client for the optional, consent-gated AI features.

Responsibilities (spec section 7.4):
- the API key stays on the backend (settings / environment only);
- configurable model, timeout and a small number of retries for transient
  provider errors; no retry for quota/rate-limit errors;
- JSON output validated against a Pydantic schema; malformed output is an
  error, never shown as if it were valid;
- clear error codes: ai_not_configured (503), ai_rate_limited (503),
  ai_timeout (504), ai_unavailable (502), ai_output_invalid (502);
- logs metadata only (purpose, model, attempts, latency, sizes), never the
  prompt or the response, which contain resume-derived text.

Callers must check consent BEFORE calling generate_json(); this module
does not know who the user is.
"""

import json
import os
import re
import time
from typing import Type, TypeVar

from pydantic import BaseModel, ValidationError

from backend.core.config import settings
from backend.core.exceptions import ExternalServiceError
from backend.core.logger import logger

T = TypeVar("T", bound=BaseModel)

_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.I)


class AIError(ExternalServiceError):
    """Provider failure with a stable error code."""


def api_key() -> str | None:
    return settings.gemini_api_key or os.getenv("GEMINI_API_KEY") or None


def is_configured() -> bool:
    return bool(api_key())


def call_provider(prompt: str, timeout: float) -> str:
    """
    One request to Gemini; returns the raw response text.
    Tests replace this function, so the real SDK is never called by the suite.
    """
    import google.generativeai as genai  # imported lazily: only needed for real calls

    genai.configure(api_key=api_key())
    model = genai.GenerativeModel(settings.gemini_model)
    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json", "temperature": 0.3},
        request_options={"timeout": timeout},
    )
    return response.text


def _classify(exc: Exception) -> tuple[str, bool]:
    """(error kind, retryable) for a provider exception."""
    try:
        from google.api_core import exceptions as gexc
    except Exception:  # pragma: no cover - SDK always installed with requirements.txt
        gexc = None
    if gexc is not None:
        if isinstance(exc, (gexc.ResourceExhausted, gexc.TooManyRequests)):
            return "rate_limited", False
        if isinstance(exc, gexc.DeadlineExceeded):
            return "timeout", True
        if isinstance(exc, (gexc.ServiceUnavailable, gexc.InternalServerError, gexc.BadGateway)):
            return "unavailable", True
        if isinstance(exc, (gexc.PermissionDenied, gexc.Unauthenticated, gexc.InvalidArgument)):
            return "configuration", False
    if isinstance(exc, TimeoutError):
        return "timeout", True
    return "unavailable", False


_ERRORS = {
    "rate_limited": (503, "ai_rate_limited",
                     "The AI provider's usage limit was reached. Try again later; your analysis is unaffected."),
    "timeout": (504, "ai_timeout", "The AI provider did not respond in time. Try again; your analysis is unaffected."),
    "unavailable": (502, "ai_unavailable", "The AI provider is unavailable right now. Your analysis is unaffected."),
    "configuration": (502, "ai_unavailable",
                      "The AI provider rejected the request (check the Gemini API key and model name)."),
}


def parse_json(text: str, schema: Type[T]) -> T:
    """Validate model output; raise ai_output_invalid when it does not match the schema."""
    try:
        data = json.loads(_FENCE.sub("", text or ""))
        return schema.model_validate(data)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        logger.warning("ai_output_invalid schema=%s error=%s", schema.__name__, type(exc).__name__)
        raise AIError("The AI response was not in the expected format, so it was discarded. Try again.",
                      status_code=502, code="ai_output_invalid")


def generate_json(prompt: str, schema: Type[T], purpose: str) -> T:
    """Call Gemini with timeout and limited retries and return validated output."""
    if not is_configured():
        raise AIError("Optional AI features are not configured on this server (no Gemini API key).",
                      status_code=503, code="ai_not_configured")
    attempts = max(1, settings.gemini_max_retries + 1)
    started = time.perf_counter()
    for attempt in range(1, attempts + 1):
        try:
            text = call_provider(prompt, settings.gemini_timeout_seconds)
        except Exception as exc:
            kind, retryable = _classify(exc)
            logger.warning("ai_call_failed purpose=%s model=%s attempt=%s kind=%s error=%s",
                           purpose, settings.gemini_model, attempt, kind, type(exc).__name__)
            if retryable and attempt < attempts:
                time.sleep(min(2.0, 0.5 * attempt))
                continue
            status, code, message = _ERRORS[kind]
            raise AIError(message, status_code=status, code=code)
        result = parse_json(text, schema)
        logger.info("ai_call_ok purpose=%s model=%s attempts=%s latency=%.2fs prompt_chars=%s response_chars=%s",
                    purpose, settings.gemini_model, attempt, time.perf_counter() - started, len(prompt), len(text or ""))
        return result
    raise AIError(_ERRORS["unavailable"][2], status_code=502, code="ai_unavailable")  # pragma: no cover
