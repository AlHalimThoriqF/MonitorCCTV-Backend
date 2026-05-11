"""add lecturer_attendance table

Revision ID: 20260501_000006
Revises: 20260421_000005
Create Date: 2026-05-01 13:45:00
"""

from alembic import op
import sqlalchemy as sa

revision = "20260501_000006"
down_revision = "20260421_000005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    # Buat tabel lecturer_attendance jika belum ada
    if "lecturer_attendance" not in existing_tables:
        op.create_table(
            "lecturer_attendance",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "session_id",
                sa.String(36),
                sa.ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column(
                "lecturer_id",
                sa.String(100),
                sa.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column(
                "camera_id",
                sa.String(36),
                sa.ForeignKey("cctv_cameras.id", ondelete="SET NULL"),
                nullable=True,
            ),
            # HADIR / TERLAMBAT / TIDAK_HADIR
            sa.Column(
                "status",
                sa.Enum("hadir", "terlambat", "tidak_hadir", name="attendancestatus"),
                nullable=False,
                server_default="tidak_hadir",
            ),
            sa.Column("first_seen_at", sa.DateTime, nullable=True),
            sa.Column("last_seen_at", sa.DateTime, nullable=True),
            sa.Column("total_duration_seconds", sa.Integer, nullable=False, server_default="0"),
            sa.Column("face_snapshot_path", sa.Text, nullable=True),
            sa.Column("confidence_score", sa.Float, nullable=True),
            sa.Column("finalized", sa.Boolean, nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now(),
                      onupdate=sa.func.now()),
            # Unique: satu dosen hanya satu record per sesi
            sa.UniqueConstraint("session_id", "lecturer_id", name="unique_lecturer_per_session"),
        )
        print("[Migration] Tabel lecturer_attendance berhasil dibuat.")
    else:
        print("[Migration] Tabel lecturer_attendance sudah ada, lewati.")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "lecturer_attendance" in inspector.get_table_names():
        op.drop_table("lecturer_attendance")
        print("[Migration] Tabel lecturer_attendance dihapus.")
