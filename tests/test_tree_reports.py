from datetime import date

from helpers_habitat import make_tree_survey
from rookery.store import Store
from rookery.tree_reports import latest_tree_conditions, tree_surveys_due


def test_tree_due_uses_latest_survey_only(store: Store) -> None:
    make_tree_survey(store, surveyed_on=date(2025, 3, 1), next_due_on=date(2026, 3, 1))
    assert tree_surveys_due(store, as_of=date(2026, 4, 1))[0].days_overdue == 31
    make_tree_survey(store, surveyed_on=date(2026, 4, 2), next_due_on=date(2027, 4, 2))
    assert tree_surveys_due(store, as_of=date(2026, 4, 3)) == []
    due_soon = tree_surveys_due(store, as_of=date(2027, 3, 1), within_days=60)
    assert [row.zone_slug for row in due_soon] == ["west-wood"]
    assert due_soon[0].days_overdue == -32


def test_latest_tree_conditions(store: Store) -> None:
    make_tree_survey(store, condition="stressed", dead_count=20)
    make_tree_survey(
        store,
        surveyed_on=date(2026, 4, 1),
        next_due_on=date(2027, 4, 1),
        condition="healthy",
        dead_count=6,
    )
    rows = latest_tree_conditions(store)
    assert [(row.condition, row.zones, row.trees, row.dead_trees) for row in rows] == [
        ("healthy", 1, 420, 6)
    ]
