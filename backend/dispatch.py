"""Manual reception and room queue. Each command and its replay receipt commit together."""
import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import require_role
from database import get_db
from hospital_clock import day_bounds, hospital_day, today_start_utc, utc_now
from models import Patient
from models.room import ClinicalService, DispatchEvent, OccupiedRoom, Room, RoomAssignment, RoomOperator, RoomShift, VisitStep
from ticket_numbers import lock_ticket_allocation, next_ticket_number

router = APIRouter(prefix="/dispatch")
desk = require_role("reception")
operator = require_role("room")
RANK = {"emergency": 1, "elderly": 2, "pregnant": 2, "follow_up": 3, "regular": 4}
LIVE = ("room_unassigned", "room_waiting", "room_called", "room_consulting")


class Command(BaseModel):
    request_key: UUID


class Issue(Command):
    service: str
    phone: str = Field(pattern=r"^[0-9]{10}$")
    priority: Literal["regular", "follow_up", "pregnant", "elderly", "emergency"]
    name: str = Field(min_length=1, max_length=120)
    age: int = Field(ge=1, le=120)


class Assign(Command):
    shift_id: int
    version: int


def ticket(p):
    return {"id": p.id, "number": p.token_number, "service": p.department,
            "priority": p.priority, "status": p.status.removeprefix("room_")}


def execute(db, claims, payload, action, change):
    lock_ticket_allocation(db)
    actor = int(claims["sub"])
    key = str(payload.request_key)
    fingerprint = hashlib.sha256((action + payload.model_dump_json()).encode()).hexdigest()
    previous = db.scalar(select(DispatchEvent).where(DispatchEvent.actor_id == actor, DispatchEvent.request_key == key))
    if previous:
        if previous.fingerprint != fingerprint:
            raise HTTPException(409, "Mã yêu cầu đã dùng cho thao tác khác")
        return json.loads(previous.receipt)
    patient, shift, now = change()
    result = ticket(patient)
    if shift:
        shift.version += 1
        result["room"] = shift.room_code
    db.add(DispatchEvent(patient_id=patient.id, actor_id=actor, request_key=key, action=action,
                         shift_id=shift.id if shift else None, at=now, fingerprint=fingerprint, receipt=json.dumps(result)))
    db.commit()
    return result


@router.post("/tickets", status_code=201)
def issue(payload: Issue, claims=Depends(desk), db: Session = Depends(get_db)):
    def change():
        now = utc_now()
        start, end = day_bounds(hospital_day(now))
        if not payload.name.strip() or not db.get(ClinicalService, payload.service):
            raise HTTPException(422, "Kiểm tra tên và dịch vụ")
        if db.scalar(select(Patient.id).where(Patient.phone == payload.phone, Patient.created_at >= start,
                     Patient.created_at < end, Patient.status.in_((*LIVE, "waiting", "called", "consulting"))).limit(1)):
            raise HTTPException(409, "Người bệnh đang có phiếu")
        p = Patient(name=payload.name.strip(), age=payload.age, phone=payload.phone, department=payload.service,
                    priority=payload.priority, created_at=now, status="room_unassigned",
                    token_number=next_ticket_number(db, payload.service, start, end))
        db.add(p)
        db.flush()
        return p, None, now
    return execute(db, claims, payload, "issue", change)


@router.get("/waiting", dependencies=[Depends(desk)])
def unassigned(db: Session = Depends(get_db)):
    return [ticket(p) for p in db.scalars(select(Patient).where(Patient.status == "room_unassigned",
            Patient.created_at >= today_start_utc()).order_by(Patient.created_at, Patient.id))]


@router.post("/tickets/{patient_id}/assign")
def assign(patient_id: int, payload: Assign, claims=Depends(desk), db: Session = Depends(get_db)):
    def change():
        now = utc_now()
        p = db.get(Patient, patient_id)
        shift = db.get(RoomShift, payload.shift_id)
        if not p or not shift:
            raise HTTPException(404, "Không tìm thấy phiếu hoặc ca")
        if p.status != "room_unassigned" or p.created_at < today_start_utc() or shift.version != payload.version:
            raise HTTPException(409, "Danh sách đã thay đổi, vui lòng chọn lại")
        if not shift.starts_at <= now < shift.ends_at or p.department not in {s.code for s in db.get(Room, shift.room_code).services}:
            raise HTTPException(409, "Ca hoặc dịch vụ không phù hợp")
        step = db.scalar(select(VisitStep).where(VisitStep.patient_id == p.id, VisitStep.sequence == 1))
        db.add(RoomAssignment(patient_id=p.id, step_id=step.id, shift_id=shift.id, assigned_at=now))
        p.status = "room_waiting"
        return p, shift, now
    return execute(db, claims, payload, f"assign/{patient_id}", change)


def shift_queue(db, shift_id):
    return list(db.scalars(select(Patient).join(VisitStep).join(RoomAssignment).where(
        RoomAssignment.shift_id == shift_id, RoomAssignment.ended_at.is_(None))).all())


def my_shift(db, claims, shift_id):
    shift = db.get(RoomShift, shift_id)
    member = db.get(RoomOperator, int(claims["sub"]))
    if not shift or not member or member.doctor_id != shift.doctor_id:
        raise HTTPException(403, "Ca này thuộc nhân viên khác")
    return shift


@router.get("/my-shifts")
def my_shifts(claims=Depends(operator), db: Session = Depends(get_db)):
    now = utc_now()
    member = db.get(RoomOperator, int(claims["sub"]))
    if not member:
        return []
    pending = select(RoomAssignment.shift_id).where(RoomAssignment.ended_at.is_(None))
    shifts = db.scalars(select(RoomShift).where(RoomShift.doctor_id == member.doctor_id,
        ((RoomShift.starts_at <= now) & (RoomShift.ends_at > now)) | RoomShift.id.in_(pending)).order_by(RoomShift.starts_at))
    return [{"id": s.id, "room": s.room_code} for s in shifts]


def queue_order(p):
    return RANK.get(p.priority, 4), p.created_at, p.id


@router.get("/shifts/{shift_id}")
def queue(shift_id: int, claims=Depends(operator), db: Session = Depends(get_db)):
    my_shift(db, claims, shift_id)
    return [ticket(p) for p in sorted(shift_queue(db, shift_id), key=queue_order)]


@router.post("/shifts/{shift_id}/call")
def call(shift_id: int, payload: Command, claims=Depends(operator), db: Session = Depends(get_db)):
    def change():
        shift = my_shift(db, claims, shift_id)
        now = utc_now()
        if db.get(OccupiedRoom, shift.room_code):
            raise HTTPException(409, "Phòng đang giữ một lượt")
        waiting = [p for p in shift_queue(db, shift.id) if p.status == "room_waiting"]
        if not waiting:
            raise HTTPException(409, "Hàng phòng trống")
        p = min(waiting, key=queue_order)
        db.add(OccupiedRoom(room_code=shift.room_code, patient_id=p.id))
        p.status = "room_called"
        return p, shift, now
    return execute(db, claims, payload, f"call/{shift_id}", change)


@router.post("/shifts/{shift_id}/tickets/{patient_id}/{action}")
def transition(shift_id: int, patient_id: int, action: Literal["start", "complete"], payload: Command,
               claims=Depends(operator), db: Session = Depends(get_db)):
    def change():
        shift = my_shift(db, claims, shift_id)
        occupant = db.get(OccupiedRoom, shift.room_code)
        assignment = db.scalar(select(RoomAssignment).join(VisitStep).where(VisitStep.patient_id == patient_id,
            RoomAssignment.shift_id == shift.id, RoomAssignment.ended_at.is_(None)))
        if not occupant or occupant.patient_id != patient_id or not assignment:
            raise HTTPException(409, "Phiếu không ở vị trí đang phục vụ của ca")
        now = utc_now()
        p = db.get(Patient, patient_id)
        expected = "room_called" if action == "start" else "room_consulting"
        if p.status != expected:
            raise HTTPException(409, "Thao tác không phù hợp với trạng thái hiện tại")
        if action == "start":
            p.status = "room_consulting"
        else:
            p.status = "completed"
            assignment.ended_at = now
            db.delete(occupant)
        return p, shift, now
    return execute(db, claims, payload, f"{action}/{shift_id}/{patient_id}", change)


@router.get("/board")
def board(db: Session = Depends(get_db)):
    rows = db.execute(select(OccupiedRoom.room_code, Patient.token_number).join(Patient)
                      .where(Patient.status == "room_called").order_by(OccupiedRoom.room_code))
    return [{"room": room, "number": number} for room, number in rows]
