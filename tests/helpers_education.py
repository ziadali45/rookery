"""Education seed builders: qualified guide and booked visits."""

from __future__ import annotations

from datetime import date

from helpers_seed import make_person, qualify_person
from rookery.school_visits import SchoolVisit, book_visit
from rookery.store import Store
from rookery.talks import Talk, schedule_talk

VISIT_ON = date(2027, 1, 15)


def education_store(store: Store) -> Store:
    make_person(store, name="Gina Guide", email="gina@example.org", role="keeper")
    qualify_person(store, person_slug="gina-guide", kind="education-guide")
    return store


def make_visit(
    store: Store,
    *,
    school_name: str = "Riverside Primary",
    visit_on: date = VISIT_ON,
    children: int = 30,
    adults: int = 3,
    fee_cents: int = 15000,
) -> SchoolVisit:
    return book_visit(
        store,
        actor="ada",
        school_name=school_name,
        visit_on=visit_on,
        children=children,
        adults=adults,
        guide_slug="gina-guide",
        fee_cents=fee_cents,
    )


def make_talk(store: Store, *, talk_on: date = VISIT_ON) -> Talk:
    return schedule_talk(
        store,
        actor="ada",
        title="Kites of the valley",
        topic="species",
        speaker_slug="gina-guide",
        talk_on=talk_on,
        audience=40,
        fee_cents=5000,
    )
