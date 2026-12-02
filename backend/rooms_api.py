from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from auth import require_role
from database import get_db
from hospital_clock import utc_now
from models import Doctor
from models.room import ClinicalService, Room, RoomShift

router = APIRouter()


class ShiftInput(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    doctor_id: int


class ServiceOut(BaseModel):
    code: str
    name: str


class ShiftOut(BaseModel):
    id: int
    version: int
    state: str
    starts_at: datetime
    ends_at: datetime
    doctor_id: int
    doctor_name: str


class RoomOut(BaseModel):
    code: str
    services: list[ServiceOut]
    shift: ShiftOut | None


def shift_summary(shift):
    return ShiftOut(id=shift.id, version=shift.version, state=shift.state, starts_at=shift.starts_at.replace(tzinfo=timezone.utc),
                    ends_at=shift.ends_at.replace(tzinfo=timezone.utc),
                    doctor_id=shift.doctor_id, doctor_name=shift.doctor.name)


@router.get("/rooms", response_model=list[RoomOut], dependencies=[Depends(require_role("hospital", "admin", "staff", "reception"))])
def list_rooms(service: str | None = None, at: AwareDatetime | None = None, db: Session = Depends(get_db)):
    instant = at.astimezone(timezone.utc).replace(tzinfo=None) if at else utc_now()
    query = select(Room).options(selectinload(Room.services)).order_by(Room.code)
    if service:
        query = query.where(Room.services.any(ClinicalService.code == service))
    shifts = db.scalars(select(RoomShift).options(joinedload(RoomShift.doctor)).where(
        RoomShift.starts_at <= instant, RoomShift.ends_at > instant))
    active = {shift.room_code: shift_summary(shift) for shift in shifts}
    return [RoomOut(code=room.code, services=[ServiceOut(code=s.code, name=s.name) for s in room.services],
                    shift=active.get(room.code)) for room in db.scalars(query)]


@router.get("/rooms/{room_code}/shifts", response_model=list[ShiftOut],
            dependencies=[Depends(require_role("hospital", "admin"))])
def upcoming_shifts(room_code: str, db: Session = Depends(get_db)):
    if not db.get(Room, room_code):
        raise HTTPException(404, "Room not found")
    shifts = db.scalars(select(RoomShift).options(joinedload(RoomShift.doctor)).where(
        RoomShift.room_code == room_code, RoomShift.ends_at > utc_now()).order_by(RoomShift.starts_at))
    return [shift_summary(shift) for shift in shifts]


@router.post("/rooms/{room_code}/shifts", response_model=ShiftOut, status_code=201,
             dependencies=[Depends(require_role("hospital", "admin"))])
def create_shift(room_code: str, payload: ShiftInput, db: Session = Depends(get_db)):
    start = payload.starts_at.astimezone(timezone.utc).replace(tzinfo=None)
    end = payload.ends_at.astimezone(timezone.utc).replace(tzinfo=None)
    if end <= start:
        raise HTTPException(422, "Shift end must follow start")
    # Serialize the overlap check and insert across workers for this room.
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    room = db.scalar(select(Room).where(Room.code == room_code).with_for_update())
    if not room or not db.get(Doctor, payload.doctor_id):
        raise HTTPException(404, "Room or doctor not found")
    conflict = db.scalar(select(RoomShift.id).where(RoomShift.room_code == room_code,
                         RoomShift.starts_at < end, RoomShift.ends_at > start).limit(1))
    if conflict:
        raise HTTPException(409, "This room already has a shift during that interval")
    shift = RoomShift(room_code=room_code, starts_at=start, ends_at=end, doctor_id=payload.doctor_id)
    db.add(shift)
    db.flush()
    result = shift_summary(shift)
    db.commit()
    return result
