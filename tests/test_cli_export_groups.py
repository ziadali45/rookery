import json
from pathlib import Path

import pytest

from helpers_cli import run_cli
from test_cli_habitat import _add_zone
from test_cli_partnerships import _add_partner


def test_export_habitat_and_partnership_groups(
    db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _add_zone(db)
    _add_partner(db)
    capsys.readouterr()
    for group, table in (("habitat", "grounds_zones"), ("partnerships", "partner_orgs")):
        output = tmp_path / f"{group}.json"
        assert run_cli(db, "export", "--group", group, "--output", str(output)) == 0
        bundle = json.loads(output.read_text(encoding="utf-8"))
        assert table in bundle["tables"]
        assert len(bundle["tables"][table]) == 1
    capsys.readouterr()
    assert run_cli(db, "export", "--csv", "zones") == 0
    assert "north-pond" in capsys.readouterr().out
    assert run_cli(db, "export", "--csv", "partners") == 0
    assert "riverside-rescue" in capsys.readouterr().out
    with pytest.raises(SystemExit) as excinfo:
        run_cli(db, "export", "--group", "no-such-group")
    assert excinfo.value.code == 2
