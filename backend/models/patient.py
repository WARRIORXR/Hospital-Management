from datetime import datetime, timezone

from sqlalchemy import Column, Date, DateTime, Index, Integer, String, event, inspect, select
from database import Base
from hospital_clock import hospital_day
from models.room import ClinicalService, VisitStep


def _utc_now_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (Index("uq_department_day_token", "department", "token_day", "token_number", unique=True),)

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    phone = Column(String, nullable=False, index=True)
    department = Column(String, nullable=False, index=True)
    token_number = Column(Integer, nullable=False)
    token_day = Column(Date, nullable=True)  # Older ambiguous tickets preserve their original numbers.
    status = Column(String, nullable=True, index=True)
    symptoms = Column(String, nullable=True)
    priority = Column(String, nullable=True)
    created_at = Column(DateTime, default=_utc_now_naive, nullable=True, index=True)


@event.listens_for(Patient, "before_insert")
def set_ticket_day(mapper, connection, patient):
    if patient.created_at is None:
        patient.created_at = _utc_now_naive()
    patient.token_day = hospital_day(patient.created_at)


@event.listens_for(Patient, "before_update")
def sync_changed_registration_date(mapper, connection, patient):
    if inspect(patient).attrs.created_at.history.has_changes() and patient.created_at:
        patient.token_day = hospital_day(patient.created_at)


@event.listens_for(Patient, "after_insert")
def create_initial_step(mapper, connection, patient):
    service = select(ClinicalService.code).where(ClinicalService.code == patient.department).scalar_subquery()
    connection.execute(VisitStep.__table__.insert().values(patient_id=patient.id, sequence=1, service_code=service))
