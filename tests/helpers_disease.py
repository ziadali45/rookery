"""Disease seeds: a condition with a declared isolation protocol."""

from __future__ import annotations

from rookery.conditions import Condition, create_condition
from rookery.store import Store


def make_condition(
    store: Store,
    *,
    name: str = "Avian influenza",
    category: str = "viral",
    isolation_days: int = 14,
    ppe_level: str = "full",
    clearance_negatives: int = 2,
    outbreak_threshold: int = 3,
    notifiable: bool = True,
    actor: str = "ada",
) -> Condition:
    return create_condition(
        store,
        actor=actor,
        name=name,
        category=category,
        isolation_days=isolation_days,
        ppe_level=ppe_level,
        clearance_negatives=clearance_negatives,
        outbreak_threshold=outbreak_threshold,
        notifiable=notifiable,
    )
