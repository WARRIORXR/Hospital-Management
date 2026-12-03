from sqlalchemy import (
    CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String,
    Table, UniqueConstraint, text,
)
from sqlalchemy.orm import relationship

from database import Base


room_services = Table(
    "room_services", Base.metadata,
    Column("room_code", ForeignKey("rooms.code"), primary_key=True),
    Column("service_code", ForeignKey("clinical_services.code"), primary_key=True),
)


class ClinicalService(Base):
    __tablename__ = "clinical_services"
    code = Column(String, primary_key=True)
    name = Column(String, nullable=False)


class TwinEvent(Base):
    __tablename__ = "twin_events"
    id = Column(Integer, primary_key=True)
    action = Column(String, nullable=False)
    patient_id = Column(Integer)
    shifts = Column(String, nullable=False)
    at = Column(DateTime, nullable=False)


class RoomSignal(Base):
    __tablename__ = "room_signals"
    shift_id = Column(ForeignKey("room_shifts.id"), primary_key=True)
    seen = Column(DateTime, nullable=False)
    verified = Column(Integer, nullable=False)


class Room(Base):
    __tablename__ = "rooms"
    code = Column(String, primary_key=True)
    services = relationship(ClinicalService, secondary=room_services, order_by=ClinicalService.code)


class RoomShift(Base):
    __tablename__ = "room_shifts"
    __table_args__ = (CheckConstraint("ends_at > starts_at"),)
    id = Column(Integer, primary_key=True)
    room_code = Column(ForeignKey("rooms.code"), nullable=False, index=True)
    starts_at = Column(DateTime, nullable=False)
    ends_at = Column(DateTime, nullable=False)
    doctor_id = Column(ForeignKey("doctors.id"), nullable=False)
    doctor = relationship("Doctor")
    version = Column(Integer, nullable=False, server_default="0")
    state = Column(String, nullable=False, server_default="open")

    def state_at(self, now):
        if now >= self.ends_at:
            return "closed"
        if now < self.starts_at:
            return "scheduled"
        return self.state


class ShiftChange(Base):
    __tablename__ = "shift_changes"
    actor_id = Column(ForeignKey("users.id"), primary_key=True)
    request_key = Column(String, primary_key=True)
    shift_id = Column(ForeignKey("room_shifts.id"), nullable=False)
    state = Column(String, nullable=False)
    version = Column(Integer, nullable=False)
    at = Column(DateTime, nullable=False)


class VisitStep(Base):
    __tablename__ = "visit_steps"
    __table_args__ = (UniqueConstraint("patient_id", "sequence"),)
    id = Column(Integer, primary_key=True)
    patient_id = Column(ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    sequence = Column(Integer, nullable=False)
    # A historical department need not have a confirmed service yet.
    service_code = Column(ForeignKey("clinical_services.code"), nullable=True)


class RoomAssignment(Base):
    __tablename__ = "room_assignments"
    __table_args__ = (
        Index("uq_step_open_assignment", "step_id", unique=True,
              sqlite_where=text("ended_at IS NULL"), postgresql_where=text("ended_at IS NULL")),
        Index("uq_visit_open_assignment", "patient_id", unique=True,
              sqlite_where=text("ended_at IS NULL"), postgresql_where=text("ended_at IS NULL")),
    )
    id = Column(Integer, primary_key=True)
    step_id = Column(ForeignKey("visit_steps.id", ondelete="CASCADE"), nullable=False)
    patient_id = Column(ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    shift_id = Column(ForeignKey("room_shifts.id"), nullable=False)
    assigned_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime)


class RoomOperator(Base):
    __tablename__ = "room_operators"
    user_id = Column(ForeignKey("users.id"), primary_key=True)
    doctor_id = Column(ForeignKey("doctors.id"), nullable=False)


class OccupiedRoom(Base):
    __tablename__ = "occupied_rooms"
    room_code = Column(ForeignKey("rooms.code"), primary_key=True)
    patient_id = Column(ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, unique=True)


class DispatchEvent(Base):
    __tablename__ = "dispatch_events"
    __table_args__ = (UniqueConstraint("actor_id", "request_key"),)
    id = Column(Integer, primary_key=True)
    patient_id = Column(ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(ForeignKey("users.id"), nullable=False)
    shift_id = Column(ForeignKey("room_shifts.id"))
    action = Column(String, nullable=False)
    at = Column(DateTime, nullable=False)
    request_key = Column(String, nullable=False)
    fingerprint = Column(String, nullable=False)
    receipt = Column(String, nullable=False)
    reason = Column(String)
    source_shift_id = Column(ForeignKey("room_shifts.id"))
