"""Common API response envelopes."""

from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool
    message: str
    data: T | None = None
    # Stable machine-readable code on failures (e.g. "not_a_pdf"); None on success
    error_code: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    processing_time: float


def start_timer() -> float:
    return perf_counter()


def build_response(
    *,
    success: bool,
    message: str,
    data: Any = None,
    start_time: float | None = None,
    error_code: str | None = None,
) -> APIResponse[Any]:
    elapsed = 0.0 if start_time is None else round(perf_counter() - start_time, 4)
    return APIResponse(
        success=success,
        message=message,
        data=data,
        error_code=error_code,
        processing_time=elapsed,
    )
