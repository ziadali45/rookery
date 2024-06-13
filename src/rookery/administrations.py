"""Prevention administrations: doses actually given, append-only.

A dose may link a schedule rule (kind and product are snapshotted so
later rule edits cannot rewrite history) and may draw stock, issued
FEFO in the same transaction so a dose never exists without its stock
movement or the other way round.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, NotFoundError
from rookery.patient_refs import require_open_patient, require_patient_id
from rookery.people import require_active_person
from rookery.prevention_rules import PREVENTION_KINDS
from rookery.records import DictRecord, list_records, row_record
from rookery.stock_movements import issue_stock
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    require_not_future_date,
)

ADMINISTER_ROLES = frozenset({"vet", "vet-nurse"})
_SELECT = (
    "SELECT prevention_administrations.*, patients.code AS patient_code,"
    " people.slug AS administered_by_slug FROM prevention_administrations"
    " JOIN patients ON patients.id = prevention_administrations.patient_id"
    " JOIN people ON people.id = prevention_administrations.administered_by_id"
)


@dataclass(frozen=True)
class Administration(DictRecord):
    id: int
    patient_code: str
    rule_id: int | None
    kind: str
    product_name: str
    administered_on: str
    administered_by_slug: str
    stock_item_slug: str
    quantity_milli: int
    note: str
    created_at: str


def administer_prevention(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    kind: str,
    product_name: str,
    administered_on: date,
    administered_by_slug: str,
    rule_id: int | None = None,
    stock_item_slug: str = "",
    quantity_milli: int = 0,
    note: str = "",
    now: datetime | None = None,
) -> Administration:
    actor = require_actor(actor)
    require_choice(kind, PREVENTION_KINDS, field="kind")
    product_name = require_name(product_name, field="product_name")
    require_non_negative_int(quantity_milli, field="quantity_milli")
    if bool(stock_item_slug) != (quantity_milli > 0):
        raise InvalidInputError("stock_item_slug and quantity_milli must be given together")
    moment = current_moment(now)
    require_not_future_date(administered_on, moment, field="administered_on")
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        admitted = parse_timestamp(str(patient["admitted_at"]), field="admitted_at").date()
        if administered_on < admitted:
            raise InvalidInputError(f"administered_on {administered_on} is before admission")
        if rule_id is not None:
            rule = conn.execute(
                "SELECT kind, product_name, species_id FROM prevention_rules WHERE id = ?",
                (rule_id,),
            ).fetchone()
            if rule is None:
                raise NotFoundError(f"no such prevention rule: {rule_id}")
            species_id = conn.execute(
                "SELECT species_id FROM patients WHERE id = ?", (int(patient["id"]),)
            ).fetchone()["species_id"]
            if int(rule["species_id"]) != int(species_id):
                raise InvalidInputError("prevention rule is for a different species")
            if str(rule["kind"]) != kind or str(rule["product_name"]) != product_name:
                raise InvalidInputError("kind/product_name do not match the linked rule")
        giver = require_active_person(
            conn, administered_by_slug, roles=ADMINISTER_ROLES, label="administered_by"
        )
        if stock_item_slug:
            issue_stock(
                store,
                actor=actor,
                item_slug=stock_item_slug,
                quantity_milli=quantity_milli,
                occurred_on=administered_on,
                patient_code=patient_code,
                reason=f"{kind}: {product_name}",
                now=now,
            )
        dose_id = insert_row(
            conn,
            "prevention_administrations",
            {
                "patient_id": int(patient["id"]),
                "rule_id": rule_id,
                "kind": kind,
                "product_name": product_name,
                "administered_on": administered_on.isoformat(),
                "administered_by_id": int(giver["id"]),
                "stock_item_slug": stock_item_slug,
                "quantity_milli": quantity_milli,
                "note": note.strip(),
                "created_at": format_timestamp(moment),
            },
        )
        store.audit(
            actor=actor,
            action="administer",
            entity="patient",
            entity_id=patient_code,
            detail=f"{kind} {product_name}",
            now=now,
        )
    row = store.connection.execute(
        f"{_SELECT} WHERE prevention_administrations.id = ?", (dose_id,)
    ).fetchone()
    return row_record(Administration, row)


def list_administrations(store: Store, patient_code: str) -> list[Administration]:
    require_patient_id(store, patient_code)
    return list_records(
        store.connection,
        Administration,
        f"{_SELECT} WHERE patients.code = ?"
        " ORDER BY prevention_administrations.administered_on, prevention_administrations.id",
        (patient_code,),
    )
