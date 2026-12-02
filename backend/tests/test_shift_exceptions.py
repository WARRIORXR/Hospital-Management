from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from create_dispatch_user import provision
from hospital_clock import utc_now
from main import app
from models import Doctor, Patient
from models.room import ClinicalService, DispatchEvent, Room, RoomAssignment, RoomShift


def test_transfer_conflict_replay_and_shift_exceptions(client, db):
    headers = {}
    doctor_ids = list(db.scalars(select(Doctor.id).order_by(Doctor.id).limit(3)))
    shifts = []
    for i, code in enumerate(["SOURCE", "DEST", "OTHER", "DESKA", "DESKB"]):
        doctor = doctor_ids[i] if i < 3 else None
        if doctor:
            room = Room(code=code, services=[db.get(ClinicalService, "surgery" if i == 2 else "general")])
            db.add(room)
            db.flush()
            shift = RoomShift(room_code=code, doctor_id=doctor, starts_at=utc_now()-timedelta(hours=1),
                              ends_at=utc_now()+timedelta(hours=2))
            db.add(shift)
            db.flush()
            shifts.append(shift.id)
        provision(db, "room" if doctor else "reception", code, code, "987654", doctor)
        login = client.post("/auth/staff-login", json={"employee_code":code, "pin":"987654"})
        headers[code] = {"Authorization":"Bearer "+login.json()["access_token"]}
    src, dst, wrong = shifts

    def post(path, who="DESKA", **body):
        return client.post("/dispatch/"+path, headers=headers[who], json={"request_key":str(uuid4()), **body})

    def version(shift_id):
        db.expire_all()
        return db.get(RoomShift, shift_id).version

    def state(new_state):
        return post(f"shifts/{dst}/state", "DEST", state=new_state, version=version(dst))

    issue = post("tickets", name="KT05", phone="9901203000", age=29, service="general", priority="regular").json()
    pid = issue["id"]
    original = db.get(Patient,pid).created_at
    assert post(f"tickets/{pid}/assign", shift_id=src, version=version(src)).status_code == 200
    transfer = f"tickets/{pid}/transfer"
    payload = dict(source_shift_id=src, source_version=version(src), reason="Lối đi thuận tiện")
    assert post(transfer, **payload, shift_id=wrong, version=version(wrong)).status_code == 409
    assert state("paused").status_code == 200
    assert post(transfer, **payload, shift_id=dst, version=version(dst)).status_code == 409
    assert state("open").status_code == 200
    payload.update(shift_id=dst, version=version(dst))
    barrier = Barrier(2)
    def submit(who):
        key = str(uuid4())
        with TestClient(app) as independent:
            barrier.wait(timeout=10)
            reply = independent.post("/dispatch/"+transfer, headers=headers[who], json={**payload, "request_key":key})
        return reply, who, key
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(submit, ("DESKA", "DESKB")))
    assert sorted(reply.status_code for reply, _, _ in responses) == [200,409]
    success, who, key = next(x for x in responses if x[0].status_code==200)
    assert post(transfer, who, **payload, request_key=key).json() == success.json()
    assert post(transfer, who, **{**payload,"reason":"Khác"}, request_key=key).status_code == 409
    assignments = list(db.scalars(select(RoomAssignment).where(RoomAssignment.patient_id==pid).order_by(RoomAssignment.id)))
    assert [(a.shift_id,a.ended_at is None) for a in assignments] == [(src,False),(dst,True)]
    event = db.scalar(select(DispatchEvent).where(DispatchEvent.action==f"transfer/{pid}"))
    assert (event.source_shift_id,event.shift_id,event.reason)==(src,dst,payload["reason"])
    assert db.get(Patient,pid).created_at == original
    assert post(f"shifts/{dst}/call","DEST").json()["id"] == pid

    def exception(action, who):
        return post(f"exceptions/{pid}/{action}",who,shift_id=dst,version=version(dst),reason="Kiểm tra tại phòng")
    assert exception("absent","SOURCE").status_code==403
    assert exception("absent","DEST").json()["status"]=="absent"
    assert not any(row["room"]=="DEST" for row in client.get("/dispatch/board").json())
    assert exception("requeue","DEST").json()["status"]=="waiting"
    assert state("closed").status_code==200
    pending = client.get("/dispatch/assigned", headers=headers["DESKA"]).json()
    assert next(row for row in pending if row["id"]==pid)["state"]=="closed"
    assert post(f"shifts/{dst}/call","DEST").status_code==409
    assert state("open").status_code==409
    assert exception("cancel","DESKA").json()["status"]=="cancelled"
    db.expire_all()
    assert all(a.ended_at for a in assignments)
