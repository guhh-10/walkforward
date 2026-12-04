"""Domain exception hierarchy.

Every failure the application can raise derives from :class:`AppError`, so the
GUI can catch one base type and present a friendly message. This is the
"exception handling" requirement applied at the domain boundary.
"""

from __future__ import annotations


class AppError(Exception):
    """Base class for all recoverable application errors."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Raised when user-supplied data breaks a domain invariant."""


class NotFoundError(AppError):
    """Raised when an entity referenced by id does not exist."""


class DuplicateError(AppError):
    """Raised when a unique constraint would be violated."""


class InsufficientFundsError(ValidationError):
    """Raised when a withdrawal would push an account below its floor."""


class PersistenceError(AppError):
    """Raised when the storage layer cannot complete an operation."""
