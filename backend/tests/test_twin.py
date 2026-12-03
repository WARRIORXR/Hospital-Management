from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event, select

from create_dispatch_user import provision
from hospital_clock import utc_now
from models import Doctor
from models.room import Room, RoomShift, ClinicalService, TwinEvent, RoomSignal


def test_twin_atomic_transfer_replay_and_reconnect(client, db):
    doctors = db.scalars(select(Doctor.id).order_by(Doctor.id).limit(2)).all()
    shifts = []
    headers = {}
    for code, doctor in zip(("TWA1", "TWB2", "TWDS"), [*doctors, None]):
        if doctor:
            db.add(Room(code=code, services=[db.get(ClinicalService, "general")]))
            db.flush()
            shift = RoomShift(room_code=code, doctor_id=doctor, starts_at=utc_now()-timedelta(hours=1),
                              ends_at=utc_now()+timedelta(hours=1))
            db.add(shift)
            db.flush()
            shifts.append(shift.id)
        provision(db, "room" if doctor else "reception", code, code, "123456", doctor)
        token = client.post("/auth/staff-login", json={"employee_code":code,"pin":"123456"}).json()["access_token"]
        headers[code] = {"Authorization":"Bearer "+token}
    desk = headers["TWDS"]
    src, dst = shifts

    def snap():
        data = client.get("/twin/snapshot", headers=desk).json()
        return data["cursor"], {r["code"]:r for r in data["rooms"]}

    def send(path, **body):
        return client.post("/dispatch/"+path, headers=desk, json={"request_key":str(uuid4()), **body})

    pid = send("tickets", service="general", phone="9900007373", priority="regular", name="KT06", age=30).json()["id"]
    assert send(f"tickets/{pid}/assign", shift_id=src, version=0).is_success
    before = snap()

    def fail_outbox(*args):
        raise RuntimeError("simulated write failure")

    transfer = dict(source_shift_id=src, source_version=1, shift_id=dst, version=0,
                    reason="KT06", request_key=str(uuid4()))
    event.listen(TwinEvent, "before_insert", fail_outbox)
    try:
        with pytest.raises(RuntimeError, match="simulated write failure"):
            send(f"tickets/{pid}/transfer", **transfer)
    finally:
        event.remove(TwinEvent, "before_insert", fail_outbox)
    assert snap() == before
    assert send(f"tickets/{pid}/transfer", **transfer).is_success
    cursor, rooms = snap()
    assert (rooms["TWA1"]["waiting"], rooms["TWB2"]["waiting"]) == (0, 1)
    assert (rooms["TWA1"]["version"], rooms["TWB2"]["version"]) == (2, 1)
    assert send(f"tickets/{pid}/transfer", **transfer).is_success
    assert snap()[0] == cursor
    path = f"/twin/shifts/{dst}/signal"
    assert client.post(path, headers=headers["TWA1"]).status_code == 403
    assert client.get("/twin/snapshot", headers=headers["TWB2"]).status_code == 403
    assert client.post(path+"?confirm=true", headers=headers["TWB2"]).json()["verified"]
    seen = db.get(RoomSignal, dst)
    seen.seen -= timedelta(seconds=46)
    db.commit()
    assert not snap()[1]["TWB2"]["verified"]
    assert not client.post(path, headers=headers["TWB2"]).json()["verified"]
    assert client.post(path+"?confirm=true", headers=headers["TWB2"]).json()["verified"]
