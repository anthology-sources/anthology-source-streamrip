"""Every error in the form of the contract: ``{"error": <code>, "message": <text>}``."""

import logging
import math
import traceback
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from anthology_source_streamrip.core.errors import RateLimited, SourceError

logger = logging.getLogger(__name__)


def _answer(status: int, code: str, message: str, **extra: int) -> JSONResponse:
    return JSONResponse({"error": code, "message": message, **extra}, status_code=status)


async def _source_error(_: Request, error: SourceError) -> JSONResponse:
    extra = {}
    if isinstance(error, RateLimited):
        seconds = (error.until - datetime.now(UTC)).total_seconds()
        extra["retry_after"] = max(1, math.ceil(seconds))
    return _answer(error.status, error.code, str(error) or error.code, **extra)


async def _invalid(_: Request, error: RequestValidationError) -> JSONResponse:
    # The refused values are left out: they may be anything, also a password.
    problems = []
    for problem in error.errors():
        place = ".".join(str(part) for part in problem["loc"] if part != "body")
        problems.append(f"{place}: {problem['msg']}" if place else problem["msg"])
    return _answer(422, "invalid_request", "; ".join(problems))


async def _http_error(_: Request, error: HTTPException) -> JSONResponse:
    # Unknown paths and methods, and bodies that cannot be read.
    code = "not_found" if error.status_code == 404 else "invalid_request"
    return _answer(error.status_code, code, str(error.detail))


async def _unexpected(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Answers unexpected errors here and not in an exception handler: the server would log those
    with their text, and the text may contain a provider's answer (issue #7)."""
    try:
        return await call_next(request)
    except Exception as error:
        logger.error(
            "%s %s failed: %s\n%s",
            request.method,
            request.url.path,
            type(error).__name__,
            "".join(traceback.format_tb(error.__traceback__)),
        )
        return _answer(500, "upstream_failed", "The service failed unexpectedly.")


def install(app: FastAPI) -> None:
    app.add_exception_handler(SourceError, _source_error)
    app.add_exception_handler(RequestValidationError, _invalid)
    app.add_exception_handler(HTTPException, _http_error)
    app.middleware("http")(_unexpected)
