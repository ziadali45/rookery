"""Access grouped counts."""

from helpers_access import make_profile
from rookery.access_counts import profiles_by_format
from rookery.store import Store


def test_profiles_by_format(store: Store) -> None:
    make_profile(store)
    rows = profiles_by_format(store)
    assert [(row.preferred_format, row.active) for row in rows] == [("large-print", 1)]
