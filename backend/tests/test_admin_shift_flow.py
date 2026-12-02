from datetime import timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from conftest import patient_headers
from create_dispatch_user import provision
from hospital_clock import utc_now
from models import Doctor
from models.room import ClinicalService, Room


def test_admin_shift_to_patient_completion(client, db):
    doctor = db.scalar(select(Doctor).order_by(Doctor.id))
    room = "UC01"
    db.add(Room(code=room, services=[db.get(ClinicalService, "general")]))
    db.commit()
    headers = {}
    for role in ("admin", "reception", "room"):
        employee = "UC01-" + role
        provision(db, role, employee, employee, "641825", doctor.id if role == "room" else None)
        token = client.post("/auth/staff-login", json={"employee_code": employee, "pin": "641825"}).json()
        headers[role] = {"Authorization": "Bearer " + token["access_token"]}

    path = f"/rooms/{room}/shifts"
    now = utc_now().replace(tzinfo=timezone.utc)
    def schedule(begin, end, role="admin"):
        return client.post(path, headers=headers[role], json={"doctor_id": doctor.id,
                           "starts_at": begin.isoformat(), "ends_at": end.isoformat()})

    later = now + timedelta(hours=1)
    assert schedule(now, later, "reception").status_code == 403
    active = schedule(now - timedelta(hours=1), later)
    assert active.status_code == 201
    shift = active.json()["id"]
    assert schedule(now, later).status_code == 409
    assert schedule(later, later + timedelta(hours=1)).status_code == 201
    listed = client.get(path, headers=headers["admin"]).json()
    assert len(listed) == 2 and listed[0]["id"] == shift
    assert client.get(path, headers=headers["reception"]).status_code == 403

    def command(path, role, **values):
        response = client.post("/dispatch/" + path, headers=headers[role],
                               json={"request_key": str(uuid4()), **values})
        assert response.is_success, response.text
        return response.json()

    phone = "9900182001"
    pid = command("tickets", "reception", service="general", priority="regular", name="Demo", age=30, phone=phone)["id"]
    command(f"tickets/{pid}/assign", "reception", shift_id=shift, version=0)
    owner = patient_headers(client, phone)
    status = f"/patients/{pid}/queue-status"
    assert client.get(status, headers=patient_headers(client, "9900182002")).status_code == 403
    assert client.get(f"/patients/{pid}", headers=owner).json()["initial_step"]["room_code"] == room
    assert client.get(status, headers=owner).json()["status"] == "room_waiting"
    for action, expected in ((f"shifts/{shift}/call", "room_called"),
                             (f"shifts/{shift}/tickets/{pid}/start", "room_consulting"),
                             (f"shifts/{shift}/tickets/{pid}/complete", "completed")):
        command(action, "room")
        assert client.get(status, headers=owner).json()["status"] == expected
