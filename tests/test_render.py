import json
from dataclasses import dataclass

import pytest

from rookery.render import emit, emit_error, emit_record, emit_records, emit_rows


@dataclass(frozen=True)
class _Stub:
    slug: str

    def to_dict(self) -> dict[str, object]:
        return {"slug": self.slug}


def test_emit_json(capsys: pytest.CaptureFixture[str]) -> None:
    emit({"slug": "red-kite"}, as_json=True, text="ignored")
    assert json.loads(capsys.readouterr().out) == {"slug": "red-kite"}


def test_emit_text(capsys: pytest.CaptureFixture[str]) -> None:
    emit({"slug": "red-kite"}, as_json=False, text="red-kite")
    assert capsys.readouterr().out == "red-kite\n"


def test_emit_rows_table(capsys: pytest.CaptureFixture[str]) -> None:
    emit_rows(
        [{"slug": "red-kite", "protected": True, "note": None}],
        as_json=False,
        columns=["slug", "protected", "note"],
        empty_text="none",
    )
    out = capsys.readouterr().out
    assert "red-kite" in out
    assert "yes" in out
    assert "-" in out


def test_emit_rows_empty(capsys: pytest.CaptureFixture[str]) -> None:
    emit_rows([], as_json=False, columns=["slug"], empty_text="no species yet")
    assert capsys.readouterr().out == "no species yet\n"
    emit_rows([], as_json=True, columns=["slug"], empty_text="no species yet")
    assert json.loads(capsys.readouterr().out) == {"rows": []}


def test_emit_record_returns_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert emit_record(_Stub("red-kite"), as_json=True, text="ignored") == 0
    assert json.loads(capsys.readouterr().out) == {"slug": "red-kite"}
    assert emit_record(_Stub("red-kite"), as_json=False, text="red-kite") == 0
    assert capsys.readouterr().out == "red-kite\n"


def test_emit_records_empty_is_negative(capsys: pytest.CaptureFixture[str]) -> None:
    assert emit_records([], as_json=False, columns=["slug"], empty_text="none") == 1
    assert capsys.readouterr().out == "none\n"
    records = [_Stub("red-kite")]
    assert emit_records(records, as_json=True, columns=["slug"], empty_text="none") == 0
    assert json.loads(capsys.readouterr().out) == {"rows": [{"slug": "red-kite"}]}


def test_emit_error_goes_to_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    emit_error("not_found", "no such species: dodo", as_json=False)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not_found" in captured.err
    emit_error("not_found", "no such species: dodo", as_json=True)
    payload = json.loads(capsys.readouterr().err)
    assert payload["error"]["code"] == "not_found"
