"""add schedule fields to enrollments

Revision ID: 20260421_000003
Revises: 20260421_000002
Create Date: 2026-04-21 16:10:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260421_000003"
down_revision = "20260421_000002"
branch_labels = None
depends_on = None


class_status_enum = sa.Enum("pagi", "sore", name="classstatus")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("enrollments")}

    if "kelas" in columns:
        return

    class_status_enum.create(bind, checkfirst=True)
    op.add_column("enrollments", sa.Column("kelas", sa.String(length=10), nullable=False, server_default="A"))
    op.add_column("enrollments", sa.Column("sks", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("enrollments", sa.Column("ruang", sa.String(length=50), nullable=False, server_default="ROOM_PENDING"))
    op.add_column("enrollments", sa.Column("hari", sa.String(length=20), nullable=False, server_default="Senin"))
    op.add_column("enrollments", sa.Column("tanggal", sa.Date(), nullable=False, server_default=sa.text("(CURRENT_DATE)")))
    op.add_column("enrollments", sa.Column("jam", sa.String(length=10), nullable=False, server_default="07:00"))
    op.add_column("enrollments", sa.Column("status_kelas", class_status_enum, nullable=False, server_default="pagi"))
    op.add_column("enrollments", sa.Column("keterangan", sa.Text(), nullable=True))

    op.alter_column("enrollments", "kelas", server_default=None)
    op.alter_column("enrollments", "sks", server_default=None)
    op.alter_column("enrollments", "ruang", server_default=None)
    op.alter_column("enrollments", "hari", server_default=None)
    op.alter_column("enrollments", "tanggal", server_default=None)
    op.alter_column("enrollments", "jam", server_default=None)
    op.alter_column("enrollments", "status_kelas", server_default=None)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("enrollments")}

    if "keterangan" in columns:
        op.drop_column("enrollments", "keterangan")
    if "status_kelas" in columns:
        op.drop_column("enrollments", "status_kelas")
    if "jam" in columns:
        op.drop_column("enrollments", "jam")
    if "tanggal" in columns:
        op.drop_column("enrollments", "tanggal")
    if "hari" in columns:
        op.drop_column("enrollments", "hari")
    if "ruang" in columns:
        op.drop_column("enrollments", "ruang")
    if "sks" in columns:
        op.drop_column("enrollments", "sks")
    if "kelas" in columns:
        op.drop_column("enrollments", "kelas")

    class_status_enum.drop(bind, checkfirst=True)
