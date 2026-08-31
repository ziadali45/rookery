"""Access summary."""

from datetime import date

from helpers_access import make_profile
from rookery.access_summary import access_summary
from rookery.store import Store


def test_summary_counts(store: Store) -> None:
    make_profile(store)
    summary = access_summary(store, as_of=date(2027, 3, 1))
    assert summary.profiles == 1 and summary.large_print == 1
