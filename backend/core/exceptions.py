"""Centralized FastAPI exception handling."""

from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.core.logger import logger
from backend.core.responses import build_response


class TalentSyncError(Exception):
    status_code = 500
    message = "Internal server error"
    code = "internal_error"

    def __init__(self, message: str | None = None, status_code: int | None = None, code: str | None = None):
        self.message = message or self.message
        self.status_code = status_code or self.status_code
        self.code = code or self.code
        super().__init__(self.message)


class FileUploadError(TalentSyncError):
    status_code = 400
    message = "File upload failed"
    code = "upload_failed"


class ExtractionError(TalentSyncError):
    """The file is a valid PDF but no usable text could be extracted."""
    status_code = 422
    message = "No text could be extracted from the PDF"
    code = "pdf_no_text"


class InvalidInputError(TalentSyncError):
    status_code = 400
    message = "Invalid input"
    code = "invalid_input"


class ExternalServiceError(TalentSyncError):
    status_code = 502
    message = "External AI service failed"
    code = "external_service_failed"


class MissingResourceError(TalentSyncError):
    status_code = 404
    message = "Required resource was not found"
    code = "not_found"


class AuthenticationError(TalentSyncError):
    status_code = 401
    message = "Sign in to continue"
    code = "not_authenticated"


class PermissionDeniedError(TalentSyncError):
    status_code = 403
    message = "You do not have permission to do this"
    code = "forbidden"


class ConflictError(TalentSyncError):
    status_code = 409
    message = "Conflict"
    code = "conflict"


class RateLimitError(TalentSyncError):
    status_code = 429
    message = "Too many requests. Wait a minute and try again."
    code = "rate_limited"


def _safe_validation_errors(errors) -> list:
    """
    Validation errors without the submitted values.

    Pydantic includes the offending input (which can be a whole resume) in
    each error; it must not be echoed to clients or written to logs.
    """
    return [
        {"loc": list(error.get("loc", ())), "msg": error.get("msg"), "type": error.get("type")}
        for error in errors
    ]


def _request_start(request: Request) -> float:
    return getattr(request.state, "start_time", perf_counter())


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(TalentSyncError)
    async def talentsync_exception_handler(request: Request, exc: TalentSyncError):
        logger.warning(
            "handled_error path=%s status=%s code=%s",
            request.url.path,
            exc.status_code,
            exc.code,
        )
        response = build_response(
            success=False,
            message=exc.message,
            data=None,
            start_time=_request_start(request),
            error_code=exc.code,
        )
        return JSONResponse(status_code=exc.status_code, content=response.model_dump(mode="json"))

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        logger.warning(
            "http_error path=%s status=%s detail=%s",
            request.url.path,
            exc.status_code,
            exc.detail,
        )
        response = build_response(
            success=False,
            message=str(exc.detail),
            data=None,
            start_time=_request_start(request),
            error_code=f"http_{exc.status_code}",
        )
        return JSONResponse(status_code=exc.status_code, content=response.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = _safe_validation_errors(exc.errors())
        logger.warning("validation_error path=%s errors=%s", request.url.path, errors)
        response = build_response(
            success=False,
            message="Request validation failed",
            data={"errors": errors},
            start_time=_request_start(request),
            error_code="validation_error",
        )
        return JSONResponse(status_code=422, content=response.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("unhandled_error id=%s path=%s", getattr(request.state, "request_id", None), request.url.path)
        response = build_response(
            success=False,
            message="Internal server error",
            data=None,
            start_time=_request_start(request),
            error_code="internal_error",
        )
        return JSONResponse(status_code=500, content=response.model_dump(mode="json"))
