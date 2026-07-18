"""Exception hierarchy for Sydear SDK."""

from typing import Optional


class SydearError(Exception):
    """Base exception. All other Sydear errors inherit from this."""
    pass


class AuthenticationError(SydearError):
    """Raised when API key is invalid, missing, or revoked (HTTP 401/403)."""
    pass


class InvalidRequestError(SydearError):
    """Raised on HTTP 400 — malformed request body, invalid params, etc."""
    pass


class RateLimitError(SydearError):
    """Raised on HTTP 429. Exposes retry_after (seconds)."""
    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after


class InsufficientSPUError(SydearError):
    """Raised on HTTP 402 — SPU balance ≤ 0."""
    pass


class APIError(SydearError):
    """Raised on other 4xx/5xx server errors. Exposes status + body."""
    def __init__(self, message: str, status: int, body: Optional[str] = None):
        super().__init__(message)
        self.status = status
        self.body = body