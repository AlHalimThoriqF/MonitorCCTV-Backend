"""refactor attendance schedule and session tables

Revision ID: 20260503_000012
Revises: 20260503_000011
Create Date: 2026-05-03 19:10:00.000000
"""

from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime, timedelta

from alembic import op
import sqlalchemy as sa

revision = "20260503_000012"
down_revision = "20260503_000011"
branch_labels = None
depends_on = None

DAY_ENUM = sa.Enum(
    "MONDAY",
    "TUESDAY",
    "WEDNESDAY",
    "THURSDAY",
    "FRIDAY",
    "SATURDAY",
    "SUNDAY",
    name="dayofweek",
)
SESSION_STATUS_ENUM = sa.Enum("OPEN", "CLOSED", name="attendancesessionstatus")
DAY_MAP = {
    "SENIN": "MONDAY",
    "SELASA": "TUESDAY",
    "RABU": "WEDNESDAY",
    "KAMIS": "THURSDAY",
    "JUMAT": "FRIDAY",
    "JUM'AT": "FRIDAY",
}


def _get_columns(inspector, table_name: str) -> set[str]:
    return {column["name"] for column in inspector.get_columns(table_name)}


def _get_unique_constraint_names(inspector, table_name: str) -> set[str]:
    return {constraint["name"] for constraint in inspector.get_unique_constraints(table_name)}


def _parse_time(value):
    if value is None:
        return None
    if hasattr(value, "time"):
        return value.time().replace(microsecond=0)

    raw = str(value).strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(raw, fmt).time()
        except ValueError:
            continue
    return None


def _ensure_date(value):
    if value is None:
        return None
    if isinstance(value, date_type):
        return value
    if hasattr(value, "date"):
        return value.date()
    return datetime.fromisoformat(str(value)).date()


def _compute_end_time(start_time, sks_value):
    base = datetime.combine(date_type.today(), start_time)
    return (base + timedelta(minutes=int(sks_value) * 50)).time().replace(microsecond=0)


def _ensure_session_enrollment(bind, session_row):
    session_date = _ensure_date(session_row["session_date"])
    start_time = _parse_time(session_row["start_time"])
    end_time = _parse_time(session_row["end_time"])
    day_of_week = DAY_MAP.get(session_date.strftime("%A").upper(), session_date.strftime("%A").upper())

    existing = bind.execute(
        sa.text(
            """
            SELECT id
            FROM enrollments
            WHERE course_id = :course_id
              AND lecturer_id = :lecturer_id
              AND day_of_week = :day_of_week
              AND start_time = :start_time
              AND end_time = :end_time
            LIMIT 1
            """
        ),
        {
            "course_id": session_row["course_id"],
            "lecturer_id": session_row["lecturer_id"],
            "day_of_week": day_of_week,
            "start_time": start_time,
            "end_time": end_time,
        },
    ).scalar()
    if existing:
        return existing

    enrollment_id = str(uuid.uuid4())
    bind.execute(
        sa.text(
            """
            INSERT INTO enrollments (id, course_id, lecturer_id, day_of_week, start_time, end_time)
            VALUES (:id, :course_id, :lecturer_id, :day_of_week, :start_time, :end_time)
            """
        ),
        {
            "id": enrollment_id,
            "course_id": session_row["course_id"],
            "lecturer_id": session_row["lecturer_id"],
            "day_of_week": day_of_week,
            "start_time": start_time,
            "end_time": end_time,
        },
    )
    return enrollment_id


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "enrollments" in inspector.get_table_names():
        enrollment_columns = _get_columns(inspector, "enrollments")
        with op.batch_alter_table("enrollments") as batch_op:
            if "day_of_week" not in enrollment_columns:
                batch_op.add_column(sa.Column("day_of_week", DAY_ENUM, nullable=True))
            if "start_time" not in enrollment_columns:
                batch_op.add_column(sa.Column("start_time", sa.Time(), nullable=True))
            if "end_time" not in enrollment_columns:
                batch_op.add_column(sa.Column("end_time", sa.Time(), nullable=True))

        enrollment_columns = _get_columns(inspector, "enrollments")
        if "hari" in enrollment_columns and "jam" in enrollment_columns:
            enrollment_rows = bind.execute(
                sa.text("SELECT id, course_id, hari, jam FROM enrollments")
            ).mappings().all()
            for row in enrollment_rows:
                day_value = DAY_MAP.get(str(row["hari"]).strip().upper(), "MONDAY")
                start_time = _parse_time(row["jam"]) or datetime.strptime("08:00", "%H:%M").time()
                course_sks = bind.execute(
                    sa.text("SELECT sks FROM courses WHERE id = :course_id"),
                    {"course_id": row["course_id"]},
                ).scalar() or 2
                end_time = _compute_end_time(start_time, course_sks)
                bind.execute(
                    sa.text(
                        """
                        UPDATE enrollments
                        SET day_of_week = :day_of_week,
                            start_time = :start_time,
                            end_time = :end_time
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": row["id"],
                        "day_of_week": day_value,
                        "start_time": start_time,
                        "end_time": end_time,
                    },
                )

        inspector = sa.inspect(bind)
        enrollment_constraints = _get_unique_constraint_names(inspector, "enrollments")
        with op.batch_alter_table("enrollments") as batch_op:
            # Create explicit indexes for FK columns to satisfy MySQL requirement before dropping the unique constraint
            all_indexes = {idx["name"] for idx in inspector.get_indexes("enrollments")}
            if "idx_enrollment_lecturer_id" not in all_indexes:
                batch_op.create_index("idx_enrollment_lecturer_id", ["lecturer_id"])
            if "idx_enrollment_course_id" not in all_indexes:
                batch_op.create_index("idx_enrollment_course_id", ["course_id"])

            if "unique_lecturer_course" in enrollment_constraints:
                batch_op.drop_constraint("unique_lecturer_course", type_="unique")

            for legacy_column in [
                "kelas",
                "sks",
                "ruang",
                "hari",
                "tanggal",
                "jam",
                "status_kelas",
                "keterangan",
            ]:
                if legacy_column in _get_columns(sa.inspect(bind), "enrollments"):
                    batch_op.drop_column(legacy_column)

            batch_op.alter_column("day_of_week", nullable=False, existing_type=DAY_ENUM)
            batch_op.alter_column("start_time", nullable=False, existing_type=sa.Time())
            batch_op.alter_column("end_time", nullable=False, existing_type=sa.Time())
            
            if "uq_enrollment_schedule" not in enrollment_constraints:
                batch_op.create_unique_constraint(
                    "uq_enrollment_schedule",
                    ["course_id", "lecturer_id", "day_of_week", "start_time", "end_time"],
                )

    if "attendance_sessions" in inspector.get_table_names():
        session_columns = _get_columns(inspector, "attendance_sessions")
        with op.batch_alter_table("attendance_sessions") as batch_op:
            if "enrollment_id" not in session_columns:
                batch_op.add_column(sa.Column("enrollment_id", sa.String(length=36), nullable=True))
            if "date_value" not in session_columns:
                batch_op.add_column(sa.Column("date_value", sa.Date(), nullable=True))
            if "start_time_value" not in session_columns:
                batch_op.add_column(sa.Column("start_time_value", sa.Time(), nullable=True))
            if "end_time_value" not in session_columns:
                batch_op.add_column(sa.Column("end_time_value", sa.Time(), nullable=True))
            if "status" not in session_columns:
                batch_op.add_column(sa.Column("status", SESSION_STATUS_ENUM, nullable=True))

        session_columns = _get_columns(inspector, "attendance_sessions")
        if "course_id" in session_columns and "lecturer_id" in session_columns:
            session_rows = bind.execute(
                sa.text(
                    """
                    SELECT id, course_id, lecturer_id, session_date, start_time, end_time
                    FROM attendance_sessions
                    """
                )
            ).mappings().all()
            for row in session_rows:
                session_date = _ensure_date(row["session_date"])
                start_time = _parse_time(row["start_time"])
                end_time = _parse_time(row["end_time"])
                enrollment_id = _ensure_session_enrollment(bind, row)
                status = "CLOSED" if datetime.combine(session_date, end_time) < datetime.utcnow() else "OPEN"
                bind.execute(
                    sa.text(
                        """
                        UPDATE attendance_sessions
                        SET enrollment_id = :enrollment_id,
                            date_value = :date_value,
                            start_time_value = :start_time_value,
                            end_time_value = :end_time_value,
                            status = :status
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": row["id"],
                        "enrollment_id": enrollment_id,
                        "date_value": session_date,
                        "start_time_value": start_time,
                        "end_time_value": end_time,
                        "status": status,
                    },
                )

        with op.batch_alter_table("attendance_sessions") as batch_op:
            # Drop legacy foreign keys before dropping columns (MySQL requirement)
            inspector = sa.inspect(bind)
            fk_names = {fk["name"] for fk in inspector.get_foreign_keys("attendance_sessions")}
            for fk_name in ["attendance_sessions_ibfk_1", "attendance_sessions_ibfk_2"]:
                if fk_name in fk_names:
                    batch_op.drop_constraint(fk_name, type_="foreignkey")

            session_columns = _get_columns(sa.inspect(bind), "attendance_sessions")
            if "course_id" in session_columns:
                batch_op.drop_column("course_id")
            if "room" in session_columns:
                batch_op.drop_column("room")
            if "lecturer_id" in session_columns:
                batch_op.drop_column("lecturer_id")
            if "session_date" in session_columns:
                batch_op.drop_column("session_date")
            if "start_time" in session_columns:
                batch_op.drop_column("start_time")
            if "end_time" in session_columns:
                batch_op.drop_column("end_time")

            if "date_value" in session_columns:
                batch_op.alter_column("date_value", new_column_name="date", existing_type=sa.Date(), nullable=False)
            if "start_time_value" in session_columns:
                batch_op.alter_column(
                    "start_time_value",
                    new_column_name="start_time",
                    existing_type=sa.Time(),
                    nullable=False,
                )
            if "end_time_value" in session_columns:
                batch_op.alter_column(
                    "end_time_value",
                    new_column_name="end_time",
                    existing_type=sa.Time(),
                    nullable=False,
                )
            
            # Ensure nullable status is updated for columns that might have been renamed or already exist
            final_columns = _get_columns(sa.inspect(bind), "attendance_sessions")
            if "enrollment_id" in final_columns:
                batch_op.alter_column("enrollment_id", nullable=False, existing_type=sa.String(length=36))
            if "status" in final_columns:
                batch_op.alter_column("status", nullable=False, existing_type=SESSION_STATUS_ENUM)

            session_constraints = _get_unique_constraint_names(inspector, "attendance_sessions")
            session_fks = {fk["name"] for fk in inspector.get_foreign_keys("attendance_sessions")}

            if "fk_attendance_sessions_enrollment_id" not in session_fks:
                batch_op.create_foreign_key(
                    "fk_attendance_sessions_enrollment_id",
                    "enrollments",
                    ["enrollment_id"],
                    ["id"],
                    ondelete="CASCADE",
                    onupdate="CASCADE",
                )
            if "uq_attendance_session_enrollment_date" not in session_constraints:
                batch_op.create_unique_constraint(
                    "uq_attendance_session_enrollment_date",
                    ["enrollment_id", "date"],
                )


def downgrade() -> None:
    raise NotImplementedError("Downgrade untuk refactor attendance schedule belum disediakan.")
