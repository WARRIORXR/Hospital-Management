"""Manual reception and room queue. Each command and its replay receipt commit together."""
import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import require_role
from database import get_db
from hospital_clock import day_bounds, hospital_day, today_start_utc, utc_now
from models import Patient
from models.room import ClinicalService, DispatchEvent, OccupiedRoom, Room, RoomAssignment, RoomOperator, RoomShift, ShiftChange, VisitStep
from ticket_numbers import lock_ticket_allocation, next_ticket_number
from models.room import TwinEvent


def record_twin(db, action, shifts, now, patient_id=None):
    versions = {s.room_code: {"shift": s.id, "version": s.version} for s in shifts}
    db.add(TwinEvent(action=action, patient_id=patient_id, shifts=json.dumps(versions), at=now))

router = APIRouter(prefix="/dispatch")
desk = require_role("reception")
operator = require_role("room")
RANK = {"emergency": 1, "elderly": 2, "pregnant": 2, "follow_up": 3, "regular": 4}
LIVE = ("room_unassigned", "room_waiting", "room_called", "room_consulting", "room_absent")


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


Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Transfer(Assign):
    source_shift_id: int
    source_version: int
    reason: Reason


class ExceptionCommand(Command):
    shift_id: int | None
    version: int | None
    reason: Reason


class ShiftCommand(Command):
    state: Literal["open", "paused", "closed"]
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
        affected = [shift]
        if isinstance(payload, Transfer):
            affected.append(db.get(RoomShift, payload.source_shift_id))
        record_twin(db, action.split("/")[0], affected, now, patient.id)
    db.add(DispatchEvent(patient_id=patient.id, actor_id=actor, request_key=key, action=action,
                         shift_id=shift.id if shift else None, at=now, fingerprint=fingerprint, receipt=json.dumps(result),
                         reason=getattr(payload, "reason", None), source_shift_id=getattr(payload, "source_shift_id", None)))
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
        if shift.state_at(now) != "open" or p.department not in {s.code for s in db.get(Room, shift.room_code).services}:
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
    return [{"id": s.id, "room": s.room_code, "state": s.state_at(now), "version": s.version} for s in shifts]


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
        if shift.state_at(now) != "open":
            raise HTTPException(409, "Ca đã ngừng nhận, quầy cần xử lý các phiếu chờ")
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


@router.get("/assigned", dependencies=[Depends(desk)])
def assigned(db: Session = Depends(get_db)):
    now = utc_now()
    rows = db.execute(select(Patient, RoomShift).select_from(RoomAssignment)
        .join(Patient, Patient.id == RoomAssignment.patient_id)
        .join(RoomShift, RoomShift.id == RoomAssignment.shift_id)
        .where(RoomAssignment.ended_at.is_(None), Patient.status.in_(("room_waiting", "room_absent")))
        .order_by(Patient.created_at, Patient.id))
    return [{**ticket(p), "room": s.room_code, "shift_id": s.id, "version": s.version,
             "state": s.state_at(now)} for p, s in rows]


def current_assignment(db, patient_id):
    return db.scalar(select(RoomAssignment).where(RoomAssignment.patient_id == patient_id,
                     RoomAssignment.ended_at.is_(None)))


def check_version(shift, expected):
    if shift.version != expected:
        raise HTTPException(409, "Ca vừa thay đổi. Hãy xem danh sách mới và chọn lại.")


@router.post("/tickets/{patient_id}/transfer")
def transfer(patient_id: int, payload: Transfer, claims=Depends(desk), db: Session = Depends(get_db)):
    def change():
        now = utc_now()
        old = current_assignment(db, patient_id)
        p = db.get(Patient, patient_id)
        if not old or old.shift_id != payload.source_shift_id or p.status != "room_waiting":
            raise HTTPException(409, "Phiếu không còn chờ ở ca đã chọn")
        source = db.get(RoomShift, old.shift_id)
        dest = db.get(RoomShift, payload.shift_id)
        check_version(source, payload.source_version)
        if not dest:
            raise HTTPException(404, "Không tìm thấy ca đích")
        check_version(dest, payload.version)
        if source.id == dest.id or dest.state_at(now) != "open":
            raise HTTPException(409, "Chọn một ca khác đang nhận lượt")
        if p.department not in {s.code for s in db.get(Room, dest.room_code).services}:
            raise HTTPException(409, "Phòng đích không thực hiện dịch vụ trên phiếu")
        old.ended_at = now
        source.version += 1
        db.flush()  # Release the unique active assignment before inserting its replacement.
        db.add(RoomAssignment(patient_id=p.id, step_id=old.step_id, shift_id=dest.id, assigned_at=now))
        return p, dest, now
    return execute(db, claims, payload, f"transfer/{patient_id}", change)


@router.post("/exceptions/{patient_id}/{action}")
def handle_exception(patient_id: int, action: Literal["absent", "requeue", "cancel"], payload: ExceptionCommand,
                     claims=Depends(require_role("reception", "room")), db: Session = Depends(get_db)):
    def change():
        now = utc_now()
        p = db.get(Patient, patient_id)
        assignment = current_assignment(db, patient_id)
        shift = db.get(RoomShift, assignment.shift_id) if assignment else None
        if claims["role"] == "room":
            if not shift or action == "cancel":
                raise HTTPException(403, "Thao tác dành cho quầy")
            my_shift(db, claims, shift.id)
        elif action == "absent":
            raise HTTPException(403, "Nhân viên phòng phải xác nhận vắng")
        if not p or (shift.id if shift else None) != payload.shift_id:
            raise HTTPException(409, "Phiếu đã đổi ca")
        if shift:
            check_version(shift, payload.version)
        if action == "absent" and shift and p.status == "room_called":
            occupant = db.get(OccupiedRoom, shift.room_code)
            if not occupant or occupant.patient_id != p.id:
                raise HTTPException(409, "Vị trí phòng đã thay đổi")
            db.delete(occupant)
            p.status = "room_absent"
        elif action == "requeue" and shift and p.status == "room_absent":
            if shift.state_at(now) != "open":
                if claims["role"] != "reception" or p.created_at < today_start_utc():
                    raise HTTPException(409, "Quầy cần xử lý phiếu vì ca đã ngừng nhận")
                assignment.ended_at = now
                p.status = "room_unassigned"
            else:
                p.status = "room_waiting"
        elif action == "cancel" and p.status in ("room_unassigned", "room_waiting", "room_absent"):
            if assignment:
                assignment.ended_at = now
            p.status = "room_cancelled"
        else:
            raise HTTPException(409, "Trạng thái phiếu đã đổi, vui lòng chọn lại")
        return p, shift, now
    return execute(db, claims, payload, f"{action}/{patient_id}", change)


@router.post("/shifts/{shift_id}/state")
def set_shift_state(shift_id: int, payload: ShiftCommand, claims=Depends(operator), db: Session = Depends(get_db)):
    lock_ticket_allocation(db)
    shift = my_shift(db, claims, shift_id)
    actor, key = int(claims["sub"]), str(payload.request_key)
    previous = db.get(ShiftChange, (actor, key))
    if previous:
        if (previous.shift_id, previous.state, previous.version) != (shift_id, payload.state, payload.version + 1):
            raise HTTPException(409, "Mã yêu cầu đã được sử dụng")
        return {"state": previous.state, "version": previous.version}
    check_version(shift, payload.version)
    now = utc_now()
    if shift.state_at(now) in ("closed", "scheduled"):
        raise HTTPException(409, "Ca chưa bắt đầu hoặc đã đóng")
    shift.state = payload.state
    shift.version += 1
    result = {"state": shift.state, "version": shift.version}
    db.add(ShiftChange(actor_id=actor, request_key=key, shift_id=shift.id, at=now, **result))
    record_twin(db, "state", [shift], now)
    db.commit()
    return result
