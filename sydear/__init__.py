"""Sydear API — chat, audio, image, music, video generation.

Thin async/sync wrapper over the Sydear REST API.
API docs: https://docs.sydear.space
Status: https://status.sydear.space
"""

from .client import Sydear
from .exceptions import (
    SydearError,
    AuthenticationError,
    RateLimitError,
    APIError,
    InvalidRequestError,
    InsufficientSPUError,
)

__version__ = "0.1.0"

__all__ = [
    "Sydear",
    "SydearError",
    "AuthenticationError",
    "RateLimitError",
    "APIError",
    "InvalidRequestError",
    "InsufficientSPUError",
]