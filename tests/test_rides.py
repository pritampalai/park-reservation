"""Tests for ride management and slot generation (tests 2–6 from manual suite)."""

from datetime import datetime, timedelta


# ── Ride CRUD ─────────────────────────────────────────────────────────────────

def test_create_two_rides(client, ride, second_ride):
    """Test 2: Two distinct rides can be created."""
    assert ride["name"] == "Space Mountain"
    assert ride["capacity_per_slot"] == 50
    assert ride["slot_interval_minutes"] == 30

    assert second_ride["name"] == "Haunted Mansion"
    assert second_ride["capacity_per_slot"] == 40
    assert second_ride["slot_interval_minutes"] == 15

    rides = client.get("/rides/").json()
    assert len(rides) == 2


def test_duplicate_ride_name_returns_409(client, ride):
    """Test 3: Creating a ride with an existing name returns 409."""
    res = client.post("/rides/", json={
        "name": "Space Mountain",
        "capacity_per_slot": 30,
        "slot_interval_minutes": 15,
    })
    assert res.status_code == 409
    assert "already exists" in res.json()["detail"]


def test_get_single_ride(client, ride):
    res = client.get(f"/rides/{ride['id']}")
    assert res.status_code == 200
    assert res.json()["id"] == ride["id"]


def test_get_nonexistent_ride_returns_404(client):
    res = client.get("/rides/9999")
    assert res.status_code == 404


# ── Slot generation ───────────────────────────────────────────────────────────

def test_generate_slots_spanning_current_time(client, ride, slots_with_active):
    """Test 4: Slots generated across now → one auto-activates with LL capacity."""
    assert len(slots_with_active) == 3

    active = [s for s in slots_with_active if s["ll_active"]]
    assert len(active) == 1, "Exactly one slot should be active"

    s = active[0]
    assert s["ll_capacity"] > 0
    assert s["ll_available"] > 0
    assert s["ll_capacity"] <= s["total_capacity"]
    assert s["standard_capacity"] == s["total_capacity"] - s["ll_capacity"]


def test_past_and_future_slots_are_inactive(slots_with_active):
    """Past and future slots must have ll_active=False."""
    inactive = [s for s in slots_with_active if not s["ll_active"]]
    assert len(inactive) == 2


def test_ll_capacity_grows_linearly(client, ride):
    """
    Slot started 20 min ago in a 30-min window → ~66% elapsed → ll_cap ≈ 33.
    Slot started 5 min ago in a 30-min window  → ~16% elapsed → ll_cap ≈  8.
    """
    now = datetime.utcnow()

    # 20-min-old slot
    open_20 = (now - timedelta(minutes=25)).strftime("%H:%M")
    close_20 = (now + timedelta(minutes=5)).strftime("%H:%M")
    res = client.post(f"/rides/{ride['id']}/slots", json={
        "date": now.strftime("%Y-%m-%d"),
        "park_open_time": open_20,
        "park_close_time": close_20,
    })
    slots_20 = [s for s in res.json() if s["ll_active"]]
    assert slots_20, "Expected an active slot (started ~25 min ago)"
    cap_20 = slots_20[0]["ll_capacity"]

    # 5-min-old slot (new ride to avoid duplicate-slot issues)
    ride2 = client.post("/rides/", json={
        "name": "Big Thunder",
        "capacity_per_slot": 50,
        "slot_interval_minutes": 30,
    }).json()
    open_5 = (now - timedelta(minutes=5)).strftime("%H:%M")
    close_5 = (now + timedelta(minutes=25)).strftime("%H:%M")
    res2 = client.post(f"/rides/{ride2['id']}/slots", json={
        "date": now.strftime("%Y-%m-%d"),
        "park_open_time": open_5,
        "park_close_time": close_5,
    })
    slots_5 = [s for s in res2.json() if s["ll_active"]]
    assert slots_5, "Expected an active slot (started ~5 min ago)"
    cap_5 = slots_5[0]["ll_capacity"]

    # Later-started slot must have less LL capacity than the older one
    assert cap_20 > cap_5, f"Expected cap_20 ({cap_20}) > cap_5 ({cap_5})"


def test_generate_slots_invalid_time_range(client, ride):
    """Slots should not be generated when open >= close."""
    res = client.post(f"/rides/{ride['id']}/slots", json={
        "date": "2026-07-01",
        "park_open_time": "22:00",
        "park_close_time": "09:00",
    })
    # No slots fit in a backwards window; response is an empty list, not an error
    assert res.status_code == 201
    assert res.json() == []


# ── Manual rebalance ──────────────────────────────────────────────────────────

def test_manual_rebalance_endpoint(client, slots_with_active):
    """Test 6: POST /admin/rebalance returns ok and active slots stay consistent."""
    res = client.post("/admin/rebalance")
    assert res.status_code == 200
    assert res.json() == {"status": "rebalanced"}

    # Active slot should still have LL capacity after rebalance
    active = next(s for s in slots_with_active if s["ll_active"])
    # Re-fetch to confirm values are stable
    ride_id = active["ride_id"]
    updated = client.get(f"/rides/{ride_id}/slots").json()
    updated_active = next(s for s in updated if s["id"] == active["id"])
    assert updated_active["ll_active"] is True
    assert updated_active["ll_capacity"] > 0
