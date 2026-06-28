"""Tests for Lightning Lane booking and cancellation (tests 5, 7–11 from manual suite)."""


# ── Booking ───────────────────────────────────────────────────────────────────

def test_book_ll_on_inactive_slot_returns_409(client, slots_with_active):
    """Test 5: Booking on a slot where ll_active=False is rejected."""
    past_slot = next(s for s in slots_with_active if not s["ll_active"])
    res = client.post("/reservations/", json={
        "slot_id": past_slot["id"],
        "guest_name": "Bob",
    })
    assert res.status_code == 409
    assert "not active" in res.json()["detail"]


def test_book_ll_on_active_slot_succeeds(client, active_slot):
    """Test 7 (Alice): Booking a LL slot on an active slot succeeds."""
    res = client.post("/reservations/", json={
        "slot_id": active_slot["id"],
        "guest_name": "Alice",
    })
    assert res.status_code == 201
    data = res.json()
    assert data["guest_name"] == "Alice"
    assert data["status"] == "active"
    assert data["slot_id"] == active_slot["id"]
    assert "id" in data


def test_book_ll_for_two_guests(client, active_slot):
    """Test 7 (Alice + Bob): Two guests can book the same active slot."""
    res_a = client.post("/reservations/", json={"slot_id": active_slot["id"], "guest_name": "Alice"})
    res_b = client.post("/reservations/", json={"slot_id": active_slot["id"], "guest_name": "Bob"})
    assert res_a.status_code == 201
    assert res_b.status_code == 201
    assert res_a.json()["id"] != res_b.json()["id"]


def test_slot_reflects_ll_booked_count(client, ride, active_slot):
    """Test 8: After two bookings, ll_booked=2 and ll_available decreases by 2."""
    initial_avail = active_slot["ll_available"]

    client.post("/reservations/", json={"slot_id": active_slot["id"], "guest_name": "Alice"})
    client.post("/reservations/", json={"slot_id": active_slot["id"], "guest_name": "Bob"})

    slots = client.get(f"/rides/{ride['id']}/slots").json()
    updated = next(s for s in slots if s["id"] == active_slot["id"])

    assert updated["ll_booked"] == 2
    assert updated["ll_available"] == initial_avail - 2


def test_book_nonexistent_slot_returns_404(client):
    res = client.post("/reservations/", json={"slot_id": 9999, "guest_name": "Alice"})
    assert res.status_code == 404


# ── Cancellation ──────────────────────────────────────────────────────────────

def test_cancel_reservation(client, booking):
    """Test 9: Cancelling an active reservation returns status=cancelled."""
    res = client.delete(f"/reservations/{booking['id']}")
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"


def test_slot_reflects_cancellation(client, ride, active_slot, booking):
    """Test 10: After cancellation ll_booked decreases by 1."""
    before = client.get(f"/rides/{ride['id']}/slots").json()
    before_slot = next(s for s in before if s["id"] == active_slot["id"])
    booked_before = before_slot["ll_booked"]

    client.delete(f"/reservations/{booking['id']}")

    after = client.get(f"/rides/{ride['id']}/slots").json()
    after_slot = next(s for s in after if s["id"] == active_slot["id"])

    assert after_slot["ll_booked"] == booked_before - 1
    assert after_slot["ll_available"] == before_slot["ll_available"] + 1


def test_double_cancel_returns_409(client, booking):
    """Test 11: Cancelling an already-cancelled reservation returns 409."""
    client.delete(f"/reservations/{booking['id']}")
    res = client.delete(f"/reservations/{booking['id']}")
    assert res.status_code == 409
    assert "already cancelled" in res.json()["detail"]


def test_cancel_nonexistent_reservation_returns_404(client):
    res = client.delete("/reservations/9999")
    assert res.status_code == 404


def test_get_reservation(client, booking):
    res = client.get(f"/reservations/{booking['id']}")
    assert res.status_code == 200
    assert res.json()["id"] == booking["id"]


# ── Capacity enforcement ──────────────────────────────────────────────────────

def test_booking_beyond_ll_capacity_returns_409(client, active_slot):
    """Filling all LL slots and then trying to book one more returns 409."""
    ll_cap = active_slot["ll_capacity"]

    for i in range(ll_cap):
        res = client.post("/reservations/", json={
            "slot_id": active_slot["id"],
            "guest_name": f"Guest {i}",
        })
        assert res.status_code == 201, f"Booking {i+1}/{ll_cap} failed unexpectedly"

    overflow = client.post("/reservations/", json={
        "slot_id": active_slot["id"],
        "guest_name": "One Too Many",
    })
    assert overflow.status_code == 409
    assert "No Lightning Lane capacity" in overflow.json()["detail"]
