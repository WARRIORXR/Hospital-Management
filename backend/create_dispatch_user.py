"""Provision a reception or room operator from the backend directory."""
import argparse
from getpass import getpass

from auth import hash_pin
from database import SessionLocal, engine
from models import Doctor, User
from models.room import RoomOperator
from schema_migrations import migrate


def provision(db, role, code, name, pin, doctor_id=None):
    if role == "room" and (doctor_id is None or not db.get(Doctor, doctor_id)):
        raise ValueError("An existing doctor ID is required for a room operator")
    if not pin.isascii() or not pin.isdigit() or not 4 <= len(pin) <= 8 or not 4 <= len(code.strip()) <= 40:
        raise ValueError("Use a 4–40 character employee code and a 4–8 digit PIN")
    user = User(employee_code=code.strip().upper(), name=name, role=role, pin_hash=hash_pin(pin))
    db.add(user)
    db.flush()
    if role == "room":
        db.add(RoomOperator(user_id=user.id, doctor_id=doctor_id))
    db.commit()
    return user


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["reception", "room"])
    parser.add_argument("code")
    parser.add_argument("name")
    parser.add_argument("--doctor-id", type=int)
    args = parser.parse_args()
    migrate(engine)
    with SessionLocal() as session:
        provision(session, args.role, args.code, args.name, getpass("PIN: "), args.doctor_id)
