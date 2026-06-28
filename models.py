from datetime import datetime
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from database import Base


class ReservationStatus(str, enum.Enum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


class Ride(Base):
    __tablename__ = "rides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    capacity_per_slot: Mapped[int] = mapped_column(Integer, nullable=False)
    slot_interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False)  # 15, 30, or 60

    slots: Mapped[list["Slot"]] = relationship("Slot", back_populates="ride", cascade="all, delete-orphan")


class Slot(Base):
    __tablename__ = "slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ride_id: Mapped[int] = mapped_column(Integer, ForeignKey("rides.id"), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    ll_capacity: Mapped[int] = mapped_column(Integer, default=0)
    standard_capacity: Mapped[int] = mapped_column(Integer)

    ll_booked: Mapped[int] = mapped_column(Integer, default=0)
    standard_booked: Mapped[int] = mapped_column(Integer, default=0)

    ll_active: Mapped[bool] = mapped_column(Boolean, default=False)

    ride: Mapped["Ride"] = relationship("Ride", back_populates="slots")
    reservations: Mapped[list["Reservation"]] = relationship("Reservation", back_populates="slot")


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slot_id: Mapped[int] = mapped_column(Integer, ForeignKey("slots.id"), nullable=False)
    guest_name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus), default=ReservationStatus.ACTIVE
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    slot: Mapped["Slot"] = relationship("Slot", back_populates="reservations")
