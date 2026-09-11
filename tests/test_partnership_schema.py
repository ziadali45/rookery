from rookery.store import BUILD_SCHEMA_VERSION, TABLES, Store


def test_partner_orgs_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 82
    assert "partner_orgs" in TABLES


def test_partner_mous_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 83
    assert "partner_mous" in TABLES


def test_partner_referrals_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 84
    assert "partner_referrals" in TABLES


def test_shared_protocols_table_exists(store: Store) -> None:
    assert BUILD_SCHEMA_VERSION >= 85
    assert "shared_protocols" in TABLES
