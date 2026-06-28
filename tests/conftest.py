from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, get_db
from main import app

SQLALCHEMY_TEST_URL = "sqlite:///./test_lightning_lane.db"

_engine = create_engine(SQLALCHEMY_TEST_URL, connect_args={"check_same_thread": False})
_TestSession = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


def _override_get_db():
    db = _TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(autouse=True)
def reset_db():
    """Recreate all tables before each test and drop them after."""
    Base.metadata.create_all(bind=_engine)
    yield
    Base.metadata.drop_all(bind=_engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def ride(client):
    res = client.post("/rides/", json={
        "name": "Space Mountain",
        "capacity_per_slot": 50,
        "slot_interval_minutes": 30,
    })
    assert res.status_code == 201
    return res.json()


@pytest.fixture
def second_ride(client):
    res = client.post("/rides/", json={
        "name": "Haunted Mansion",
        "capacity_per_slot": 40,
        "slot_interval_minutes": 15,
    })
    assert res.status_code == 201
    return res.json()


@pytest.fixture
def slots_with_active(client, ride):
    """
    Generate slots where the park opened 50 min ago and closes in 40 min.
    With 30-min intervals this gives:
      slot 1: [now-50m, now-20m] — past
      slot 2: [now-20m, now+10m] — active (~2/3 elapsed → ~33 LL slots out of 50)
      slot 3: [now+10m, now+40m] — future
    Returns the full list of slot dicts.
    """
    now = datetime.utcnow()
    open_t = (now - timedelta(minutes=50)).strftime("%H:%M")
    close_t = (now + timedelta(minutes=40)).strftime("%H:%M")
    date = now.strftime("%Y-%m-%d")

    res = client.post(f"/rides/{ride['id']}/slots", json={
        "date": date,
        "park_open_time": open_t,
        "park_close_time": close_t,
    })
    assert res.status_code == 201
    return res.json()


@pytest.fixture
def active_slot(slots_with_active):
    """Return the single slot that is currently active and has LL capacity."""
    slot = next(
        (s for s in slots_with_active if s["ll_active"] and s["ll_available"] > 0),
        None,
    )
    assert slot is not None, "No active LL slot found — check time-window fixture"
    return slot


@pytest.fixture
def booking(client, active_slot):
    """Create one active LL reservation for Alice."""
    res = client.post("/reservations/", json={
        "slot_id": active_slot["id"],
        "guest_name": "Alice",
    })
    assert res.status_code == 201
    return res.json()
