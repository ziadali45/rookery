"""Habitat and partnership data survives backup and restore."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helpers_habitat import make_invasive_case, make_trap, make_water_test
from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.backup import create_backup, restore_backup, verify_backup
from rookery.grounds_zones import list_zones
from rookery.habitat_timeline import zone_timeline
from rookery.partner_orgs import list_partners
from rookery.partner_timeline import partner_timeline
from rookery.store import Store
from rookery.trap_captures import record_capture

UTC = timezone.utc


def test_backup_restore_preserves_habitat_and_partners(tmp_path: Path) -> None:
    database = tmp_path / "centre.db"
    store = Store(database)
    make_water_test(store)
    make_invasive_case(store)
    trap = make_trap(store)
    record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 20, 3, 15, tzinfo=UTC),
        confidence="possible",
        now=datetime(2026, 7, 1, tzinfo=UTC),
    )
    make_mou(store)
    make_referral(store)
    make_protocol(store)
    store.close()

    backup = tmp_path / "centre.bak.db"
    result = create_backup(database, backup)
    assert result.size_bytes > 0
    assert verify_backup(backup) == result.sha256

    restored_path = tmp_path / "restored.db"
    restore_backup(backup, restored_path)
    restored = Store(restored_path)
    try:
        assert [zone.slug for zone in list_zones(restored)] == ["north-pond"]
        assert [partner.slug for partner in list_partners(restored)] == ["riverside-rescue"]
        zone_kinds = {event.kind for event in zone_timeline(restored, "north-pond")}
        assert {"water-test", "invasive-treatment", "trap-capture"} <= zone_kinds
        partner_kinds = {event.kind for event in partner_timeline(restored, "riverside-rescue")}
        assert {"mou", "referral-out", "protocol"} <= partner_kinds
        counts = {
            table: restored.connection.execute(
                f"SELECT COUNT(*) FROM {table}"  # noqa: S608 - fixed table names
            ).fetchone()[0]
            for table in (
                "grounds_zones",
                "water_tests",
                "invasive_control",
                "camera_traps",
                "trap_captures",
                "partner_orgs",
                "partner_mous",
                "partner_referrals",
                "shared_protocols",
            )
        }
        assert all(count == 1 for count in counts.values())
    finally:
        restored.close()
