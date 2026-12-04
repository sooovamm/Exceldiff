"""Application-level exceptions and exception handlers.

Business/service code raises these typed errors; the API layer translates
them into consistent JSON responses with proper HTTP status codes. This keeps
routes thin and error shapes uniform across the whole API.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.config import get_settings

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base class for expected, handled application errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "app_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class ValidationError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class UnsupportedFileError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    code = "unsupported_file"


class FileTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    code = "file_too_large"


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


def _error_response(code: str, message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach handlers that convert AppError (and friends) into JSON."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error_response(exc.code, exc.message, exc.status_code)

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Log the full traceback server-side (metadata only — never the file
        # contents) so failures are diagnosable.
        logger.exception(
            "Unhandled error on %s %s: %s",
            request.method, request.url.path, type(exc).__name__,
        )
        # In development, surface the error type/message to speed debugging.
        # In production, stay generic so internals are never leaked.
        message = "An unexpected error occurred."
        if not get_settings().is_production:
            message = f"{type(exc).__name__}: {exc}"
        return _error_response(
            "internal_error",
            message,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
