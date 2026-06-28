from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Ride, Slot
from schemas import RideCreate, RideResponse, SlotGenerateRequest, SlotResponse
from services.slot_manager import generate_slots

router = APIRouter(prefix="/rides", tags=["rides"])


def _slot_to_response(slot: Slot) -> SlotResponse:
    return SlotResponse(
        id=slot.id,
        ride_id=slot.ride_id,
        start_time=slot.start_time,
        end_time=slot.end_time,
        total_capacity=slot.total_capacity,
        ll_capacity=slot.ll_capacity,
        standard_capacity=slot.standard_capacity,
        ll_booked=slot.ll_booked,
        standard_booked=slot.standard_booked,
        ll_active=slot.ll_active,
        ll_available=max(slot.ll_capacity - slot.ll_booked, 0),
        standard_available=max(slot.standard_capacity - slot.standard_booked, 0),
    )


@router.post("/", response_model=RideResponse, status_code=201)
def create_ride(payload: RideCreate, db: Session = Depends(get_db)):
    if db.query(Ride).filter(Ride.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Ride with this name already exists")
    ride = Ride(**payload.model_dump())
    db.add(ride)
    db.commit()
    db.refresh(ride)
    return ride


@router.get("/", response_model=list[RideResponse])
def list_rides(db: Session = Depends(get_db)):
    return db.query(Ride).all()


@router.get("/{ride_id}", response_model=RideResponse)
def get_ride(ride_id: int, db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")
    return ride


@router.post("/{ride_id}/slots", response_model=list[SlotResponse], status_code=201)
def create_slots(ride_id: int, payload: SlotGenerateRequest, db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")
    slots = generate_slots(db, ride, payload.date, payload.park_open_time, payload.park_close_time)
    return [_slot_to_response(s) for s in slots]


@router.get("/{ride_id}/slots", response_model=list[SlotResponse])
def list_slots(ride_id: int, db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if not ride:
        raise HTTPException(status_code=404, detail="Ride not found")
    slots = db.query(Slot).filter(Slot.ride_id == ride_id).order_by(Slot.start_time).all()
    return [_slot_to_response(s) for s in slots]
