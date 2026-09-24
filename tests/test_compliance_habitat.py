from datetime import date

from helpers_habitat import make_invasive_case, make_tree_survey
from rookery.compliance_calendar import compliance_calendar
from rookery.store import Store


def test_habitat_deadlines_join_calendar(store: Store) -> None:
    make_tree_survey(store)
    make_invasive_case(store)
    rows = compliance_calendar(store, as_of=date(2026, 6, 15), within_days=365)
    kinds = {(row.kind, row.label) for row in rows}
    assert ("tree-survey-due", "west-wood") in kinds
    assert ("invasive-follow-up", "north-pond:Himalayan balsam") in kinds
