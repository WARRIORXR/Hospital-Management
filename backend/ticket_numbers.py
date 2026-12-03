from sqlalchemy import func, select, text

from models import Patient


def lock_ticket_allocation(db):
    """Hold through commit so duplicate-phone and next-number reads stay consistent."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(6710102)"))
    elif not db.connection().connection.driver_connection.in_transaction:
        db.execute(text("BEGIN IMMEDIATE"))


def next_ticket_number(db, department, start, end):
    highest = db.scalar(select(func.max(Patient.token_number)).where(
        Patient.department == department, Patient.created_at >= start, Patient.created_at < end))
    return (highest or 0) + 1
