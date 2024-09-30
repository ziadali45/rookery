from pathlib import Path

from helpers_funding import make_awarded, make_cost
from rookery.doctor import inspect_database
from rookery.grant_spend import link_cost
from rookery.store import Store


def test_doctor_flags_overspent_grant(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    grant = make_awarded(store, amount_cents=100000)
    cost = make_cost(store, amount_cents=50000)
    link_cost(store, actor="ada", grant_slug=grant.slug, cost_id=cost.id)
    store.connection.execute("UPDATE grants SET amount_cents = 40000")
    store.close()
    report = inspect_database(path)
    finding = next(f for f in report.findings if f.check == "overspent_grants")
    assert finding.status == "fail"
    assert "1 grant(s)" in finding.detail
