from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Reservation, ReservationStatus, Slot
from schemas import ReservationCreate, ReservationResponse
from services.slot_manager import rebalance_slot

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.post("/", response_model=ReservationResponse, status_code=201)
def book_ll_slot(payload: ReservationCreate, db: Session = Depends(get_db)):
    slot = db.get(Slot, payload.slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    if not slot.ll_active:
        raise HTTPException(status_code=409, detail="Lightning Lane is not active for this slot")
    if slot.ll_booked >= slot.ll_capacity:
        raise HTTPException(status_code=409, detail="No Lightning Lane capacity available for this slot")

    reservation = Reservation(slot_id=slot.id, guest_name=payload.guest_name)
    db.add(reservation)
    slot.ll_booked += 1
    db.commit()
    db.refresh(reservation)

    rebalance_slot(db, slot)
    return reservation


@router.delete("/{reservation_id}", response_model=ReservationResponse)
def cancel_reservation(reservation_id: int, db: Session = Depends(get_db)):
    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.status == ReservationStatus.CANCELLED:
        raise HTTPException(status_code=409, detail="Reservation already cancelled")

    reservation.status = ReservationStatus.CANCELLED
    slot = db.get(Slot, reservation.slot_id)
    if slot and slot.ll_booked > 0:
        slot.ll_booked -= 1
    db.commit()
    db.refresh(reservation)

    if slot:
        rebalance_slot(db, slot)
    return reservation


@router.get("/{reservation_id}", response_model=ReservationResponse)
def get_reservation(reservation_id: int, db: Session = Depends(get_db)):
    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    return reservation
