"""Errors of the service; ``code`` is one of the contract's error codes."""

from datetime import datetime


class SourceError(Exception):
    """Base class. The message is shown to users: plain words, never a provider's raw answer."""

    code = "upstream_failed"
    status = 502


class NotFound(SourceError):
    code = "not_found"
    status = 404


class UnsupportedLink(SourceError):
    code = "unsupported_link"
    status = 422


class InvalidRequest(SourceError):
    code = "invalid_request"
    status = 422


class LoginRequired(SourceError):
    code = "login_required"
    status = 401


class LogoutIncomplete(SourceError):
    """Something of the session is still stored; the core repeats the logout."""

    code = "logout_incomplete"
    status = 500


class RateLimited(SourceError):
    code = "rate_limited"
    status = 429

    def __init__(self, message: str, until: datetime) -> None:
        super().__init__(message)
        self.until = until


class UpstreamFailed(SourceError):
    """The provider could not be reached or answered with an error."""
