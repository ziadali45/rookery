from datetime import date, datetime, timezone

import pytest

from rookery.errors import InvalidInputError
from rookery.validation import (
    basis_points,
    current_moment,
    due_state,
    expiry_window,
    format_timestamp,
    parse_date,
    parse_timestamp,
    require_actor,
    require_choice,
    require_date_window,
    require_email,
    require_name,
    require_optional_choice,
    require_period,
    require_range,
    slugify,
    stamp_now,
)


def test_actor_must_be_named() -> None:
    assert require_actor("  ada  ") == "ada"
    with pytest.raises(InvalidInputError):
        require_actor("   ")


def test_range_is_inclusive_and_refuses_outside() -> None:
    assert require_range(1, field="score", low=1, high=9) == 1
    assert require_range(9, field="score", low=1, high=9) == 9
    with pytest.raises(InvalidInputError):
        require_range(10, field="score", low=1, high=9)


def test_name_must_not_be_blank() -> None:
    assert require_name(" Red kite ") == "Red kite"
    with pytest.raises(InvalidInputError):
        require_name("")


def test_email_is_normalised_and_checked() -> None:
    assert require_email("Ada@Example.ORG") == "ada@example.org"
    with pytest.raises(InvalidInputError):
        require_email("not-an-email")


def test_slugify() -> None:
    assert slugify("Red Kite!") == "red-kite"
    assert slugify("  Eurasian   otter ") == "eurasian-otter"
    with pytest.raises(InvalidInputError):
        slugify("!!!")


def test_timestamp_requires_timezone_and_normalises_to_utc() -> None:
    parsed = parse_timestamp("2026-12-28T05:58:00+02:00")
    assert parsed.tzinfo == timezone.utc
    assert format_timestamp(parsed) == "2026-12-28T03:58:00Z"
    assert format_timestamp(parse_timestamp("2026-12-28T03:58:00Z")) == "2026-12-28T03:58:00Z"
    with pytest.raises(InvalidInputError):
        parse_timestamp("2026-12-28T03:58:00")
    with pytest.raises(InvalidInputError):
        parse_timestamp("yesterday")


def test_stamp_now_uses_injected_moment_or_current_utc() -> None:
    pinned = datetime(2026, 12, 28, 5, 58, tzinfo=timezone.utc)
    assert current_moment(pinned) is pinned
    assert stamp_now(pinned) == "2026-12-28T05:58:00Z"
    assert current_moment().tzinfo == timezone.utc
    assert stamp_now().endswith("Z")


def test_parse_date() -> None:
    assert parse_date("2026-12-28").isoformat() == "2026-12-28"
    with pytest.raises(InvalidInputError):
        parse_date("28/12/2026")


def test_require_choice_lists_allowed_values() -> None:
    assert require_choice("aviary", ("aviary", "pond"), field="habitat") == "aviary"
    with pytest.raises(InvalidInputError, match="aviary, pond"):
        require_choice("cave", ("aviary", "pond"), field="habitat")


def test_require_period_and_basis_points() -> None:
    assert require_period(date(2026, 1, 1), None) == ("2026-01-01", None)
    with pytest.raises(InvalidInputError, match="before start"):
        require_period(date(2026, 2, 1), date(2026, 1, 1))
    assert basis_points(1, 3) == 3333
    assert basis_points(1, 8) == 1250
    assert basis_points(1, 160) == 63  # 62.5 rounds half-up
    assert basis_points(0, 0) is None


def test_require_date_window() -> None:
    require_date_window(date(2026, 1, 1), date(2026, 1, 1))
    with pytest.raises(InvalidInputError, match=r"expires_on .* is before issued_on"):
        require_date_window(
            date(2026, 2, 1), date(2026, 1, 1), start_field="issued_on", end_field="expires_on"
        )


def test_expiry_window_is_inclusive_and_refuses_negative() -> None:
    assert expiry_window(date(2026, 1, 1), 30) == ("2026-01-01", "2026-01-31")
    assert expiry_window(date(2026, 1, 1), 0) == ("2026-01-01", "2026-01-01")
    with pytest.raises(InvalidInputError, match="within_days"):
        expiry_window(date(2026, 1, 1), -1)


def test_due_state_derivation() -> None:
    assert due_state(None, date(2026, 1, 1)) == "clear"
    assert due_state("2026-01-01", date(2026, 1, 2)) == "overdue"
    assert due_state("2026-01-20", date(2026, 1, 1)) == "due-soon"
    assert due_state("2026-03-01", date(2026, 1, 1)) == "clear"


def test_require_optional_choice() -> None:
    assert require_optional_choice(None, ("open", "done"), field="status") is None
    assert require_optional_choice("open", ("open", "done"), field="status") == "open"
    with pytest.raises(InvalidInputError, match="status"):
        require_optional_choice("pending", ("open", "done"), field="status")
