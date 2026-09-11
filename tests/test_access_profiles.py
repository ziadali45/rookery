"""Access profile rules."""

import pytest

from helpers_access import make_profile
from rookery.access_profiles import list_profiles, set_profile_status
from rookery.errors import InvalidInputError
from rookery.store import Store


def test_large_print_needs_big_enough_type(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="large-print needs"):
        make_profile(store, font_points=12)
    profile = make_profile(store)
    assert profile.font_points == 18
    set_profile_status(store, actor="ada", slug=profile.slug, new_status="inactive")
    assert list_profiles(store, status="active") == []
