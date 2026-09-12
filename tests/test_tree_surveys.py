from datetime import date

import pytest

from helpers_habitat import make_tree_survey
from rookery.errors import InvalidInputError
from rookery.store import Store
from rookery.tree_surveys import list_tree_surveys


def test_tree_survey_record_and_list(store: Store) -> None:
    survey = make_tree_survey(store)
    assert survey.zone_slug == "west-wood" and survey.tree_count == 420
    make_tree_survey(store, surveyed_on=date(2026, 9, 1), condition="stressed", dead_count=11)
    rows = list_tree_surveys(store, zone_slug="west-wood")
    assert [row.condition for row in rows] == ["stressed", "healthy"]


def test_tree_survey_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="dead_count"):
        make_tree_survey(store, dead_count=421)
    with pytest.raises(InvalidInputError, match="condition"):
        make_tree_survey(store, condition="fine")
    with pytest.raises(InvalidInputError, match="next_due_on"):
        make_tree_survey(store, next_due_on=date(2026, 3, 1))
    with pytest.raises(InvalidInputError, match="tree_count"):
        make_tree_survey(store, tree_count=-1)
