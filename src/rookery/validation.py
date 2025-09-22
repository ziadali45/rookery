"""Shared input validation for actors, names, slugs, and timestamps.

Validation lives in one place so every entity refuses the same bad
values the same way. Nothing here silently repairs input: a blank actor
or an unparseable timestamp is an error, never a default.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from rookery.errors import InvalidInputError

_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

MAX_NAME_LENGTH = 200
MAX_ACTOR_LENGTH = 80


def require_actor(actor: str) -> str:
    """Return the trimmed actor name, refusing blank attribution."""
    cleaned = actor.strip()
    if not cleaned:
        raise InvalidInputError("actor must not be blank; every mutation is attributed")
    if len(cleaned) > MAX_ACTOR_LENGTH:
        raise InvalidInputError(f"actor is longer than {MAX_ACTOR_LENGTH} characters")
    return cleaned


def require_name(name: str, *, field: str = "name") -> str:
    cleaned = name.strip()
    if not cleaned:
        raise InvalidInputError(f"{field} must not be blank")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidInputError(f"{field} is longer than {MAX_NAME_LENGTH} characters")
    return cleaned


def require_email(email: str, *, field: str = "email") -> str:
    cleaned = email.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise InvalidInputError(f"{field} is not a valid email address: {email!r}")
    return cleaned


def slugify(name: str) -> str:
    """Derive a stable slug from a display name, refusing empty results."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not slug or not _SLUG_RE.match(slug):
        raise InvalidInputError(f"cannot derive a slug from name: {name!r}")
    return slug


def require_slug(slug: str, *, field: str = "slug") -> str:
    if not _SLUG_RE.match(slug):
        raise InvalidInputError(f"{field} is not a valid slug: {slug!r}")
    return slug


def parse_timestamp(text: str, *, field: str = "timestamp") -> datetime:
    """Parse an ISO-8601 timestamp; naive values are refused, not assumed."""
    cleaned = text.strip()
    candidate = cleaned[:-1] + "+00:00" if cleaned.endswith(("Z", "z")) else cleaned
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        raise InvalidInputError(f"{field} is not an ISO-8601 timestamp: {text!r}") from None
    if parsed.tzinfo is None:
        raise InvalidInputError(f"{field} must carry a timezone offset: {text!r}")
    return parsed.astimezone(timezone.utc)


def current_moment(now: datetime | None = None) -> datetime:
    """The injected moment, or the current UTC time when none is given.

    Domain functions accept ``now`` so tests can pin time; this is the
    one place that decides what an omitted moment means.
    """
    return now if now is not None else datetime.now(timezone.utc)


def stamp_now(now: datetime | None = None) -> str:
    """Stored UTC stamp for ``now`` (or the current time when omitted)."""
    return format_timestamp(current_moment(now))


def format_timestamp(moment: datetime) -> str:
    """Render an aware datetime as a UTC ISO-8601 string with ``Z``."""
    if moment.tzinfo is None:
        raise InvalidInputError("cannot format a naive timestamp")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_date(text: str, *, field: str = "date") -> date:
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        raise InvalidInputError(f"{field} is not an ISO date (YYYY-MM-DD): {text!r}") from None


def require_choice(value: str, choices: tuple[str, ...], *, field: str) -> str:
    if value not in choices:
        allowed = ", ".join(choices)
        raise InvalidInputError(f"{field} must be one of: {allowed}; got {value!r}")
    return value


def require_optional_choice(
    value: str | None, choices: tuple[str, ...], *, field: str
) -> str | None:
    """Validate an optional list filter; absence stays absence."""
    if value is not None:
        require_choice(value, choices, field=field)
    return value


def require_positive_int(value: int, *, field: str) -> int:
    if value <= 0:
        raise InvalidInputError(f"{field} must be positive: {value}")
    return value


def require_range(value: int, *, field: str, low: int, high: int) -> int:
    """Inclusive integer range; out-of-range values refused, not clamped."""
    if not low <= value <= high:
        raise InvalidInputError(f"{field} must be between {low} and {high}: {value}")
    return value


def require_non_negative_int(value: int, *, field: str) -> int:
    if value < 0:
        raise InvalidInputError(f"{field} must not be negative: {value}")
    return value


def require_not_future_date(day: date, moment: datetime, *, field: str) -> date:
    """Refuse a business date after today; never silently clamp it."""
    if day > moment.date():
        raise InvalidInputError(f"{field} is in the future: {day}")
    return day


def require_not_future_timestamp(moment_value: datetime, moment: datetime, *, field: str) -> str:
    """Refuse a timestamp after now, returning its stored UTC stamp."""
    stamp = format_timestamp(moment_value)
    if moment_value > moment:
        raise InvalidInputError(f"{field} is in the future: {stamp}")
    return stamp


def require_date_window(
    start: date, end: date, *, start_field: str = "starts_on", end_field: str = "ends_on"
) -> None:
    """Refuse a validity window that ends before it starts."""
    if end < start:
        raise InvalidInputError(f"{end_field} {end} is before {start_field} {start}")


def require_period(start: date | None, end: date | None) -> tuple[str | None, str | None]:
    """Inclusive report period as ISO text; reversed periods refused."""
    if start is not None and end is not None and end < start:
        raise InvalidInputError(f"period end {end} is before start {start}")
    return (
        start.isoformat() if start is not None else None,
        end.isoformat() if end is not None else None,
    )


def expiry_window(as_of: date, within_days: int) -> tuple[str, str]:
    """Inclusive expiry-report window as ISO text; negative refused."""
    require_non_negative_int(within_days, field="within_days")
    return as_of.isoformat(), (as_of + timedelta(days=within_days)).isoformat()


def due_state(due_on: str | None, as_of: date, *, warn_days: int = 30) -> str:
    """overdue / due-soon / clear derived from one due date."""
    if due_on is None:
        return "clear"
    days = (date.fromisoformat(due_on) - as_of).days
    if days < 0:
        return "overdue"
    return "due-soon" if days <= warn_days else "clear"


def basis_points(part: int, whole: int) -> int | None:
    """Exact share in basis points, half-up; None when whole is zero.

    A rate over an empty population is unknown, never a silent zero.
    """
    if whole <= 0:
        return None
    return (part * 20000 + whole) // (2 * whole)
