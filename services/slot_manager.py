"""
LL capacity is allocated using a linear time-based formula:

    ll_capacity = floor(total_capacity × elapsed_ratio)

where elapsed_ratio = (now - slot.start_time) / (slot.end_time - slot.start_time),
clamped to [0, 1].

Interpretation: at the start of each slot window, all capacity belongs to the standard
queue. As the slot progresses (simulating physical queue buildup), the system
progressively opens more LL capacity — reaching 100% at slot end.

The cron job calls cron_rebalance_all() every 5 minutes.
Every booking or cancellation also calls rebalance_slot() on the affected slot
so availability is always consistent with the current allocation.
"""

import math
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from models import Ride, Slot


def _compute_ll(slot: Slot, now: datetime) -> int:
    elapsed = (now - slot.start_time).total_seconds()
    duration = (slot.end_time - slot.start_time).total_seconds()
    ratio = min(max(elapsed / duration, 0.0), 1.0)
    return math.floor(slot.total_capacity * ratio)


def _write_ll(slot: Slot, new_ll: int) -> None:
    effective_ll = max(new_ll, slot.ll_booked)   # never shrink below already-booked
    effective_ll = min(effective_ll, slot.total_capacity)
    slot.ll_capacity = effective_ll
    slot.standard_capacity = slot.total_capacity - effective_ll
    # ll_active means the slot window is open; capacity may still be 0 early in the window
    slot.ll_active = True


def rebalance_slot(db: Session, slot: Slot) -> None:
    """Rebalance a single slot. Called after every booking or cancellation."""
    now = datetime.utcnow()
    if now < slot.start_time:
        return  # slot hasn't started; leave at 0
    _write_ll(slot, _compute_ll(slot, now))
    db.commit()


def cron_rebalance_all(db: Session) -> None:
    """Called every 5 minutes. Activates and rebalances all slots within their window."""
    now = datetime.utcnow()
    active = (
        db.query(Slot)
        .filter(Slot.start_time <= now, Slot.end_time > now)
        .all()
    )
    for slot in active:
        _write_ll(slot, _compute_ll(slot, now))
    if active:
        db.commit()


def generate_slots(
    db: Session,
    ride: Ride,
    date_str: str,
    open_time_str: str,
    close_time_str: str,
) -> list[Slot]:
    """Generate time slots for a ride on a given operating day."""
    from datetime import date as date_type

    date = datetime.strptime(date_str, "%Y-%m-%d").date()
    open_dt = datetime.combine(date, datetime.strptime(open_time_str, "%H:%M").time())
    close_dt = datetime.combine(date, datetime.strptime(close_time_str, "%H:%M").time())
    interval = timedelta(minutes=ride.slot_interval_minutes)

    slots: list[Slot] = []
    current = open_dt
    while current + interval <= close_dt:
        slot = Slot(
            ride_id=ride.id,
            start_time=current,
            end_time=current + interval,
            total_capacity=ride.capacity_per_slot,
            ll_capacity=0,
            standard_capacity=ride.capacity_per_slot,
            ll_booked=0,
            standard_booked=0,
            ll_active=False,
        )
        db.add(slot)
        slots.append(slot)
        current += interval

    db.commit()
    for slot in slots:
        db.refresh(slot)

    # If any generated slots are already within their window (e.g. park opened hours ago),
    # activate them immediately instead of waiting for the next cron tick.
    now = datetime.utcnow()
    for slot in slots:
        if slot.start_time <= now < slot.end_time:
            _write_ll(slot, _compute_ll(slot, now))
    db.commit()

    return slots
