import sqlite3
from dataclasses import dataclass

import pytest

from rookery.errors import NotFoundError
from rookery.records import DictRecord, fetch_record, list_by_status, list_records, row_record


@dataclass(frozen=True)
class _Stub(DictRecord):
    id: int
    slug: str
    protected: bool
    weight_g: int | None
    archived_at: str | None


def _row(values: tuple[object, ...]) -> sqlite3.Row:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE stub (id INTEGER, slug TEXT, protected INTEGER,"
        " weight_g INTEGER, archived_at TEXT)"
    )
    conn.execute("INSERT INTO stub VALUES (?, ?, ?, ?, ?)", values)
    row = conn.execute("SELECT * FROM stub").fetchone()
    conn.close()
    return row


def test_row_record_converts_each_field_type() -> None:
    record = row_record(_Stub, _row((7, "red-kite", 1, 1200, None)))
    assert record == _Stub(7, "red-kite", True, 1200, None)


def test_row_record_keeps_optional_values() -> None:
    record = row_record(_Stub, _row((7, "red-kite", 0, None, "2026-12-28T00:00:00Z")))
    assert record.protected is False
    assert record.weight_g is None
    assert record.archived_at == "2026-12-28T00:00:00Z"


def test_dict_record_renders_fields() -> None:
    assert _Stub(7, "red-kite", True, 1200, None).to_dict() == {
        "id": 7,
        "slug": "red-kite",
        "protected": True,
        "weight_g": 1200,
        "archived_at": None,
    }


def test_fetch_and_list_records() -> None:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE stub (id INTEGER, slug TEXT, protected INTEGER,"
        " weight_g INTEGER, archived_at TEXT)"
    )
    conn.execute("INSERT INTO stub VALUES (7, 'red-kite', 1, 1200, NULL)")
    found = fetch_record(
        conn,
        _Stub,
        "SELECT * FROM stub WHERE slug = ?",
        ("red-kite",),
        label="stub",
        key="red-kite",
    )
    assert found.id == 7
    assert list_records(conn, _Stub, "SELECT * FROM stub") == [found]
    with pytest.raises(NotFoundError, match="no such stub: missing"):
        fetch_record(
            conn,
            _Stub,
            "SELECT * FROM stub WHERE slug = ?",
            ("missing",),
            label="stub",
            key="missing",
        )
    conn.close()


def test_list_by_status_refuses_unlisted_table() -> None:
    conn = sqlite3.connect(":memory:")
    with pytest.raises(ValueError, match="unlisted"):
        list_by_status(
            conn,
            _Stub,
            "SELECT * FROM stub",
            table="stub; DROP",
            status=None,
            order_by="id",
        )
    conn.close()


def test_row_record_refuses_non_dataclass() -> None:
    with pytest.raises(TypeError):
        row_record(int, _row((7, "red-kite", 1, 1200, None)))  # type: ignore[type-var]
