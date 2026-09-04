"""Typed errors with stable codes and documented exit statuses.

Every failure Rookery reports on purpose is a :class:`RookeryError`.
The ``code`` is stable across releases so scripts can branch on it;
the message is for humans and may be reworded. ``exit_status`` follows
the CLI contract: 1 for a negative or partial answer, 2 for unusable
input or environment.
"""

from __future__ import annotations


class RookeryError(Exception):
    """Base class for every deliberate Rookery failure."""

    code = "rookery_error"
    exit_status = 2

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidInputError(RookeryError):
    """The caller supplied a value the domain refuses."""

    code = "invalid_input"
    exit_status = 2


class NotFoundError(RookeryError):
    """A referenced record does not exist."""

    code = "not_found"
    exit_status = 1


class ConflictError(RookeryError):
    """The request clashes with current state (capacity, overlap, rules)."""

    code = "conflict"
    exit_status = 1


class StateTransitionError(RookeryError):
    """A state machine refused the requested transition."""

    code = "invalid_transition"
    exit_status = 1


class PermissionRuleError(RookeryError):
    """A segregation-of-duties or qualification rule refused the action."""

    code = "not_permitted"
    exit_status = 1


class StorageError(RookeryError):
    """The database or filesystem could not serve the request."""

    code = "storage_error"
    exit_status = 2


class PartialAnswerError(RookeryError):
    """Some rows answered and some failed; never reported as success."""

    code = "partial_answer"
    exit_status = 1
