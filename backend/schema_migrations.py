"""Apply the QueueLess schema before API startup or demo import."""
from sqlalchemy import inspect, select, text, update

from database import Base
from hospital_clock import hospital_day
from models import Patient


def seed_rooms(conn):
    """Idempotent even when an existing site has extra rooms or services."""
    for code, name in (("general", "Nội tổng quát"), ("surgery", "Ngoại")):
        conn.execute(text("INSERT INTO clinical_services (code, name) VALUES (:code, :name) "
                          "ON CONFLICT (code) DO NOTHING"), {"code": code, "name": name})
    for room, service in (("P101", "general"), ("P102", "general"), ("P103", "surgery")):
        conn.execute(text("INSERT INTO rooms (code) VALUES (:code) ON CONFLICT (code) DO NOTHING"), {"code": room})
        conn.execute(text("INSERT INTO room_services (room_code, service_code) VALUES (:room, :service) "
                          "ON CONFLICT (room_code, service_code) DO NOTHING"), {"room": room, "service": service})


def migrate(engine):
    with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            conn.execute(text("SELECT pg_advisory_xact_lock(6710101)"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY)"))
        if conn.execute(text("SELECT version FROM schema_migrations WHERE version=1")).first():
            upgrade_dispatch(conn)
            upgrade_shift_exceptions(conn)
            upgrade_twin(conn)
            return

        inspector = inspect(conn)
        if inspector.has_table("patients"):
            columns = {column["name"] for column in inspector.get_columns("patients")}
            if "created_at" not in columns:
                conn.execute(text("ALTER TABLE patients ADD COLUMN created_at TIMESTAMP"))
                conn.execute(text("UPDATE patients SET created_at=CURRENT_TIMESTAMP"))
            if "token_day" not in columns:
                conn.execute(text("ALTER TABLE patients ADD COLUMN token_day DATE"))

        Base.metadata.create_all(conn)
        seed_rooms(conn)
        # Retain old IDs and even duplicate historical ticket numbers. Reserve
        # the first copy of each number, leaving ambiguous duplicates undated.
        occupied = set()
        patients = Patient.__table__
        for row in conn.execute(select(patients.c.id, patients.c.department, patients.c.token_number,
                                       patients.c.created_at).order_by(patients.c.id)):
            if row.created_at:
                day = hospital_day(row.created_at)
                key = (row.department, day, row.token_number)
                if key not in occupied:
                    conn.execute(update(patients).where(patients.c.id == row.id).values(token_day=day))
                    occupied.add(key)
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_department_day_token "
                          "ON patients (department, token_day, token_number)"))
        conn.execute(text("""
            INSERT INTO visit_steps (patient_id, sequence, service_code)
            SELECT p.id, 1, s.code FROM patients p
            LEFT JOIN clinical_services s ON s.code=p.department
            WHERE NOT EXISTS (SELECT 1 FROM visit_steps v WHERE v.patient_id=p.id AND v.sequence=1)
        """))
        conn.execute(text("INSERT INTO schema_migrations (version) VALUES (1)"))
        upgrade_dispatch(conn)
        upgrade_shift_exceptions(conn)
        upgrade_twin(conn)


def upgrade_twin(conn):
    if not conn.execute(text("SELECT version FROM schema_migrations WHERE version=4")).first():
        from models.room import RoomSignal, TwinEvent
        for model in (RoomSignal, TwinEvent):
            model.__table__.create(conn, checkfirst=True)
        conn.execute(text("INSERT INTO schema_migrations (version) VALUES (4)"))


def upgrade_shift_exceptions(conn):
    if conn.execute(text("SELECT version FROM schema_migrations WHERE version=3")).first():
        return
    from models.room import ShiftChange
    for table, column, definition in (
        ("room_shifts", "state", "VARCHAR NOT NULL DEFAULT 'open'"),
        ("dispatch_events", "reason", "VARCHAR"),
        ("dispatch_events", "source_shift_id", "INTEGER REFERENCES room_shifts(id)"),
    ):
        if column not in {c["name"] for c in inspect(conn).get_columns(table)}:
            conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    ShiftChange.__table__.create(conn, checkfirst=True)
    conn.execute(text("INSERT INTO schema_migrations (version) VALUES (3)"))


def upgrade_dispatch(conn):
    if conn.execute(text("SELECT version FROM schema_migrations WHERE version=2")).first():
        return
    if "version" not in {c["name"] for c in inspect(conn).get_columns("room_shifts")}:
        conn.execute(text("ALTER TABLE room_shifts ADD COLUMN version INTEGER NOT NULL DEFAULT 0"))
    if "patient_id" not in {c["name"] for c in inspect(conn).get_columns("room_assignments")}:
        conn.execute(text("ALTER TABLE room_assignments ADD COLUMN patient_id INTEGER REFERENCES patients(id) ON DELETE CASCADE"))
        conn.execute(text("UPDATE room_assignments SET patient_id=(SELECT patient_id FROM visit_steps WHERE visit_steps.id=room_assignments.step_id)"))
        conn.execute(text("CREATE UNIQUE INDEX uq_visit_open_assignment ON room_assignments(patient_id) WHERE ended_at IS NULL"))
    Base.metadata.create_all(conn)
    conn.execute(text("INSERT INTO schema_migrations (version) VALUES (2)"))


if __name__ == "__main__":
    from database import engine
    migrate(engine)
