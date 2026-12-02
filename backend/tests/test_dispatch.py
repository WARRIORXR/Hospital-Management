from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from conftest import patient_headers
from create_dispatch_user import provision
from hospital_clock import utc_now
from main import app
from models import Doctor
from models.room import DispatchEvent, RoomShift


def test_manual_dispatch_two_rooms(client, db):
    doctors = list(db.scalars(select(Doctor).order_by(Doctor.id).limit(2)))
    now = utc_now()
    headers, shifts = {}, {}
    for code, doctor in zip(["P101", "P102", "DESK"], [*doctors, None]):
        employee = "TEST-" + code
        provision(db, "room" if doctor else "reception", employee, employee, "987654", doctor.id if doctor else None)
        login = client.post("/auth/staff-login", json={"employee_code":employee, "pin":"987654"})
        headers[code] = {"Authorization": "Bearer " + login.json()["access_token"]}
        if doctor:
            shift = RoomShift(room_code=code, starts_at=now-timedelta(hours=1),
                              ends_at=now+timedelta(hours=2), doctor_id=doctor.id)
            db.add(shift)
            db.commit()
            shifts[code] = shift.id

    def post(path, who="DESK", key=None, **body):
        return client.post("/dispatch/" + path, json={"request_key":key or str(uuid4()), **body}, headers=headers[who])

    def race(paths):
        barrier = Barrier(2)
        def run(args):
            path, who = args
            with TestClient(app) as independent:
                barrier.wait(timeout=10)
                return independent.post("/dispatch/" + path, headers=headers[who], json={"request_key":str(uuid4())})
        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(run, paths))

    ids, numbers = [], []
    for i, room in enumerate(["P101","P102","P102"]):
        key = str(uuid4())
        payload = dict(name="Test", age=30, phone=f"990123400{i}", service="general", priority="emergency" if i==2 else "regular")
        issued = post("tickets", key=key, **payload)
        assert issued.status_code == 201, issued.text
        assert post("tickets", key=key, **payload).json() == issued.json()
        pid = issued.json()["id"]
        ids.append(pid)
        numbers.append(issued.json()["number"])
        assert any(t["id"]==pid for t in client.get("/dispatch/waiting", headers=headers["DESK"]).json())
        version = 1 if i == 2 else 0
        target = dict(shift_id=shifts[room], version=version)
        if version:
            assert post(f"tickets/{pid}/assign",shift_id=shifts[room], version=0).status_code==409
        assign_key = str(uuid4())
        assigned = post(f"tickets/{pid}/assign",key=assign_key,**target)
        assert assigned.status_code == 200, assigned.text
        assert post(f"tickets/{pid}/assign",key=assign_key,**target).json() == assigned.json()
    first, second = (f"shifts/{shifts[r]}" for r in ["P101","P102"])
    surgical = RoomShift(room_code="P103", doctor_id=doctors[0].id,
                         starts_at=now-timedelta(hours=1), ends_at=now+timedelta(hours=1))
    db.add(surgical)
    db.commit()
    extra = post("tickets", name="Mismatch", age=40, phone="9901234099", service="general", priority="regular").json()
    assert post(f"tickets/{extra['id']}/assign", shift_id=surgical.id, version=0).status_code == 409
    assert client.get("/dispatch/waiting",headers=headers["DESK"]).json()[0]["id"] == extra["id"]
    assert client.get("/dispatch/"+first, headers=headers["P102"]).status_code == 403
    assert post(first+"/call", "DESK").status_code == 403
    assert client.get("/dispatch/waiting",headers=headers["P101"]).status_code == 403
    assert client.get(f"/patients/{ids[0]}", headers=patient_headers(client,"9901234001")).status_code == 403
    own = client.get(f"/patients/{ids[0]}", headers=patient_headers(client,"9901234000"))
    assert own.json()["initial_step"]["room_code"]=="P101"
    results = race([(first+"/call","P101"),(second+"/call","P102")])
    assert [r.json()["id"] for r in results] == [ids[0],ids[2]]
    assert client.get("/dispatch/board").json() == [{"room":"P101","number":numbers[0]},{"room":"P102","number":numbers[2]}]
    assert post(first+f"/tickets/{ids[0]}/start","P101").status_code == 200
    action = second + f"/tickets/{ids[2]}/"
    assert post(action+"complete","P102").status_code == 409
    start_key = str(uuid4())
    started = post(action+"start","P102",start_key)
    assert started.status_code == 200
    assert post(action+"start","P102",start_key).json() == started.json()
    assert post(second+"/call","P102").status_code == 409
    assert post(action+"complete","P102").status_code == 200
    assert sorted(r.status_code for r in race([(second+"/call","P102")]*2)) == [200,409]
    events = list(db.scalars(select(DispatchEvent).where(DispatchEvent.patient_id==ids[2]).order_by(DispatchEvent.id)))
    assert [e.action.split("/")[0] for e in events] == ["issue","assign","call","start","complete"]
    assert all(e.actor_id and e.at for e in events)
