import pytest

from rookery.errors import InvalidInputError
from rookery.money import format_cents, parse_cents, require_non_negative, split_cents


@pytest.mark.parametrize(
    ("text", "cents"),
    [("0", 0), ("12", 1200), ("12.3", 1230), ("12.34", 1234), ("-5.00", -500), ("+0.01", 1)],
)
def test_parse_cents_accepts_plain_decimals(text: str, cents: int) -> None:
    assert parse_cents(text) == cents


@pytest.mark.parametrize(
    "text", ["10.005", "1,000.00", "$5", "1e3", "", "abc", "12.34.5", ".5", "5."]
)
def test_parse_cents_refuses_ambiguous_or_fractional(text: str) -> None:
    with pytest.raises(InvalidInputError):
        parse_cents(text)


@pytest.mark.parametrize(
    ("cents", "text"), [(0, "0.00"), (1, "0.01"), (1234, "12.34"), (-500, "-5.00")]
)
def test_format_cents(cents: int, text: str) -> None:
    assert format_cents(cents) == text
    assert parse_cents(text) == cents


def test_split_cents_sums_back_and_is_fair() -> None:
    for total in (0, 1, 100, 101, 9999):
        for parts in (1, 2, 3, 7):
            shares = split_cents(total, parts)
            assert sum(shares) == total
            assert max(shares) - min(shares) <= 1


def test_split_cents_refuses_non_positive_parts() -> None:
    with pytest.raises(InvalidInputError):
        split_cents(100, 0)


def test_require_non_negative() -> None:
    assert require_non_negative(0) == 0
    with pytest.raises(InvalidInputError):
        require_non_negative(-1)
