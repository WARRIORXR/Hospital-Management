"""Reception's read model of physical rooms and their live dispatch activity."""
import asyncio
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from database import get_db, SessionLocal
from dispatch import desk, operator, my_shift, record_twin
from hospital_clock import utc_now
from models import Patient
from models.room import Room, RoomAssignment, RoomShift, RoomSignal, TwinEvent
from ticket_numbers import lock_ticket_allocation

router = APIRouter(prefix="/twin")
TIMEOUT = timedelta(seconds=45)


@router.post("/shifts/{shift_id}/signal")
def signal(shift_id: int, confirm: bool = False, claims=Depends(operator), db: Session = Depends(get_db)):
    lock_ticket_allocation(db)
    shift = my_shift(db, claims, shift_id)
    now = utc_now()
    if not shift.starts_at <= now < shift.ends_at:
        raise HTTPException(409, "Ngoài giờ ca")
    row = db.get(RoomSignal, shift_id)
    if row is None:
        row = RoomSignal(shift_id=shift_id, verified=0)
        db.add(row)
    elif now - row.seen >= TIMEOUT:
        row.verified = 0
    row.seen = now
    if confirm:
        row.verified = 1
    record_twin(db, "confirm" if confirm else "signal", [shift], now)
    db.commit()
    return {"verified": bool(row.verified)}


@router.get("/snapshot", dependencies=[Depends(desk)])
def snapshot(db: Session = Depends(get_db)):
    # Cursor, occupancy and queues must describe the same committed instant.
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
    else:
        db.execute(text("BEGIN"))
    now = utc_now()
    cursor = db.scalar(select(func.max(TwinEvent.id))) or 0
    current = {s.room_code: s for s in db.scalars(select(RoomShift).where(
        RoomShift.starts_at <= now, RoomShift.ends_at > now))}
    queues = {}
    rows = db.execute(select(RoomShift.room_code, Patient.status, Patient.token_number)
                      .select_from(RoomAssignment).join(Patient, Patient.id == RoomAssignment.patient_id)
                      .join(RoomShift).where(RoomAssignment.ended_at.is_(None)))
    for code, status, number in rows:
        queues.setdefault(code, []).append((status, number))
    rooms = []
    for room in db.scalars(select(Room).order_by(Room.code)):
        shift = current.get(room.code)
        signal = db.get(RoomSignal, shift.id) if shift else None
        queue = queues.get(room.code, [])
        slot = next(((s, n) for s, n in queue if s in ("room_called", "room_consulting")), None)
        rooms.append({"code": room.code, "services": [s.name for s in room.services],
                      "doctor": shift.doctor.name if shift else None,
                      "state": shift.state if shift else "closed", "version": shift.version if shift else None,
                      "waiting": sum(s == "room_waiting" for s, _ in queue),
                      "slot": slot[0][5:] if slot else "empty", "number": slot[1] if slot else None,
                      "seen": signal.seen.isoformat()+"Z" if signal else None,
                      "verified": bool(signal and signal.verified and now - signal.seen < TIMEOUT)})
    return {"cursor": cursor, "rooms": rooms, "at": now.isoformat()+"Z"}


def changes(after):
    with SessionLocal() as db:
        return [{"id": e.id, "action": e.action, "at": e.at.isoformat()+"Z", "rooms": json.loads(e.shifts)}
                for e in db.scalars(select(TwinEvent).where(TwinEvent.id > after).order_by(TwinEvent.id).limit(100))]


@router.get("/events")
def events(after: int = Query(ge=0), claims=Depends(desk)):
    async def stream():
        cursor = after
        # A bounded connection periodically reauthenticates and refreshes schedule boundaries.
        for tick in range(30):
            batch = await run_in_threadpool(changes, cursor)
            if batch:
                cursor = batch[-1]["id"]
                yield "data: " + json.dumps({"cursor": cursor, "events": batch}) + "\n\n"
            elif tick % 10 == 0:
                yield "data: {}\n\n"
            await asyncio.sleep(0.5)
    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
