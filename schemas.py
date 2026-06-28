from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


# --- Ride ---

class RideCreate(BaseModel):
    name: str
    capacity_per_slot: int = Field(gt=0)
    slot_interval_minutes: Literal[15, 30, 60]


class RideResponse(BaseModel):
    id: int
    name: str
    capacity_per_slot: int
    slot_interval_minutes: int

    model_config = {"from_attributes": True}


# --- Slot Generation ---

class SlotGenerateRequest(BaseModel):
    date: str = Field(description="Date to generate slots for, format: YYYY-MM-DD")
    park_open_time: str = Field(description="Park open time, format: HH:MM (24h)")
    park_close_time: str = Field(description="Park close time, format: HH:MM (24h)")


class SlotResponse(BaseModel):
    id: int
    ride_id: int
    start_time: datetime
    end_time: datetime
    total_capacity: int
    ll_capacity: int
    standard_capacity: int
    ll_booked: int
    standard_booked: int
    ll_active: bool
    ll_available: int
    standard_available: int

    model_config = {"from_attributes": True}


# --- Reservation ---

class ReservationCreate(BaseModel):
    slot_id: int
    guest_name: str


class ReservationResponse(BaseModel):
    id: int
    slot_id: int
    guest_name: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
