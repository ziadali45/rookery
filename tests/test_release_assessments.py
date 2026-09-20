from helpers import seed_ready_patient
from rookery.store import Store


def test_seed_ready_patient_reaches_ready_for_release(store: Store) -> None:
    patient = seed_ready_patient(store)
    assert patient.status == "ready-for-release"
    assert patient.weight_g == 1300
