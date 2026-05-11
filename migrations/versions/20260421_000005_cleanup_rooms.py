"""sync attendance_sessions and cleanup rooms

Revision ID: 20260421_000005
Revises: 20260421_000004
Create Date: 2026-04-21 22:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260421_000005"
down_revision = "20260421_000004"
branch_labels = None
depends_on = None


def _find_fk_name(inspector, table_name: str, column_name: str) -> str | None:
    for fk in inspector.get_foreign_keys(table_name):
        if column_name in fk.get("constrained_columns", []):
            return fk.get("name")
    return None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    
    # 1. Tangani tabel cctv_cameras (hapus FK ke rooms jika ada)
    if "cctv_cameras" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("cctv_cameras")}
        if "room_id" in columns:
            fk_name = _find_fk_name(inspector, "cctv_cameras", "room_id")
            if fk_name:
                op.drop_constraint(fk_name, "cctv_cameras", type_="foreignkey")
            op.drop_column("cctv_cameras", "room_id")

    # 2. Tangani tabel attendance_sessions
    if "attendance_sessions" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("attendance_sessions")}
        
        # Hapus room_id jika ada
        if "room_id" in columns:
            fk_name = _find_fk_name(inspector, "attendance_sessions", "room_id")
            if fk_name:
                op.drop_constraint(fk_name, "attendance_sessions", type_="foreignkey")
            op.drop_column("attendance_sessions", "room_id")
        
        # Tambah room (String) jika belum ada
        if "room" not in columns:
            op.add_column("attendance_sessions", sa.Column("room", sa.String(50), nullable=True))
            # Isi default jika perlu agar bisa NOT NULL
            op.execute("UPDATE attendance_sessions SET room = 'Ruangan Default' WHERE room IS NULL")
            op.alter_column("attendance_sessions", "room", existing_type=sa.String(50), nullable=False)

    # 3. Hapus tabel rooms jika masih ada
    if "rooms" in inspector.get_table_names():
        op.drop_table("rooms")

    # 4. Hapus tabel staff_profiles jika masih ada (deprecated)
    if "staff_profiles" in inspector.get_table_names():
        op.drop_table("staff_profiles")


def downgrade() -> None:
    # Downgrade opsional karena tabel rooms sudah dianggap deprecated
    # Namun demi kelengkapan, kita bisa buat kolom room_id kembali jika perlu
    pass
