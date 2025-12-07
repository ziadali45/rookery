from helpers import make_coshh
from rookery.coshh_timeline import coshh_timeline
from rookery.store import Store


def test_coshh_timeline(store: Store) -> None:
    make_coshh(store)
    events = coshh_timeline(store, "disinfectant-concentrate")
    assert [event.kind for event in events] == ["assessed", "review-due"]
    assert events[0].summary == "corrosive in chemical store"
