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


def call_provider(
    prompt: str,
    timeout: float,
    response_schema: Type[BaseModel] | None = None,
    max_output_tokens: int = 4096,
) -> str:
    """
    One request to Gemini; returns the raw response text.
    Tests replace this function, so the real SDK is never called by the suite.
    """
    from google import genai
    from google.genai import types

    key = api_key()
    if not key:
        raise AIError("Optional AI features are not configured on this server (no Gemini API key).",
                      status_code=503, code="ai_not_configured")

    # The new SDK expresses HttpOptions.timeout in milliseconds. Keep the
    # existing setting in seconds at the application boundary.
    http_options = types.HttpOptions(timeout=max(1, int(timeout * 1000)))
    with genai.Client(api_key=key, http_options=http_options) as client:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=response_schema,
                temperature=0.3,
                max_output_tokens=max_output_tokens,
            ),
        )
    text = response.text or ""
    candidates = getattr(response, "candidates", None) or []
    finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    finish_reason = getattr(finish_reason, "name", str(finish_reason or "unknown"))
    usage = getattr(response, "usage_metadata", None)
    logger.info(
        "ai_provider_response model=%s finish_reason=%s response_chars=%s output_tokens=%s thought_tokens=%s",
        settings.gemini_model, finish_reason, len(text),
        getattr(usage, "candidates_token_count", "unknown"),
        getattr(usage, "thoughts_token_count", "unknown"),
    )
    return text


def _classify(exc: Exception) -> tuple[str, bool]:
    """(error kind, retryable) for a provider exception."""
    try:
        from google.genai import errors as genai_errors
    except Exception:  # pragma: no cover - SDK always installed with requirements.txt
        genai_errors = None
    if genai_errors is not None:
        if isinstance(exc, genai_errors.APIError):
            code = exc.code
            if code == 429:
                return "rate_limited", False
            if code in (408, 504):
                return "timeout", True
            if code in (500, 502, 503):
                return "unavailable", True
            if code in (400, 401, 403):
                return "configuration", False
    try:
        import httpx
    except Exception:  # pragma: no cover - SDK always installed with requirements.txt
        httpx = None
    if httpx is not None and isinstance(exc, httpx.TimeoutException):
        return "timeout", True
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
        paths = []
        if isinstance(exc, ValidationError):
            paths = [".".join(str(part) for part in item["loc"]) for item in exc.errors()]
        logger.warning("ai_output_invalid schema=%s error=%s fields=%s",
                       schema.__name__, type(exc).__name__, ",".join(paths[:12]) or "-")
        raise AIError("The AI response was not in the expected format, so it was discarded. Try again.",
                      status_code=502, code="ai_output_invalid")


def generate_json(prompt: str, schema: Type[T], purpose: str) -> T:
    """Call Gemini with timeout and limited retries and return validated output."""
    if not is_configured():
        raise AIError("Optional AI features are not configured on this server (no Gemini API key).",
                      status_code=503, code="ai_not_configured")
    attempts = max(1, settings.gemini_max_retries + 1)
    started = time.perf_counter()
    request_prompt = prompt
    # Roadmap output contains repeated, nested checklist data. Give that schema
    # enough completion budget without changing the Resume Coach request budget.
    max_output_tokens = 8192 if purpose == "career_roadmap" else 4096
    for attempt in range(1, attempts + 1):
        try:
            text = call_provider(request_prompt, settings.gemini_timeout_seconds, schema,
                                 max_output_tokens=max_output_tokens)
            result = parse_json(text, schema)
        except Exception as exc:
            if isinstance(exc, AIError) and exc.code == "ai_output_invalid" and attempt < attempts:
                logger.warning("ai_validation_retry purpose=%s model=%s attempt=%s schema=%s",
                               purpose, settings.gemini_model, attempt, schema.__name__)
                request_prompt = (prompt + "\n\nCORRECTION: Your previous response could not be validated. "
                                  "Return one complete JSON object matching the supplied response schema exactly. "
                                  "Use the required field names and types; do not add prose or omit required fields.")
                continue
            if isinstance(exc, AIError) and exc.code == "ai_output_invalid":
                raise
            kind, retryable = _classify(exc)
            missing_module = exc.name if isinstance(exc, ModuleNotFoundError) else "-"
            logger.warning(
                "ai_call_failed purpose=%s model=%s attempt=%s kind=%s error=%s missing_module=%s",
                purpose, settings.gemini_model, attempt, kind, type(exc).__name__, missing_module,
            )
            if retryable and attempt < attempts:
                time.sleep(min(2.0, 0.5 * attempt))
                continue
            status, code, message = _ERRORS[kind]
            raise AIError(message, status_code=status, code=code)
        logger.info("ai_call_ok purpose=%s model=%s attempts=%s latency=%.2fs prompt_chars=%s response_chars=%s",
                    purpose, settings.gemini_model, attempt, time.perf_counter() - started,
                    len(request_prompt), len(text or ""))
        return result
    raise AIError(_ERRORS["unavailable"][2], status_code=502, code="ai_unavailable")  # pragma: no cover
