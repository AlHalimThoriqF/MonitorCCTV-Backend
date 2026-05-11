"""add username to users, migrate from nim/nip

Revision ID: 20260421_000004
Revises: 20260421_000003
Create Date: 2026-04-21 22:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260421_000004"
down_revision = "20260421_000003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Periksa kolom yang ada
    columns = {col["name"] for col in inspector.get_columns("users")}

    # Tambah kolom username jika belum ada
    if "username" not in columns:
        op.add_column(
            "users",
            sa.Column("username", sa.String(100), nullable=True),
        )

        # Migrasi data lama → username
        if "nim" in columns:
            op.execute("UPDATE users SET username = nim WHERE username IS NULL")
        elif "nip" in columns:
            op.execute("UPDATE users SET username = nip WHERE username IS NULL")

        # Fallback: gunakan prefix email agar tidak NULL
        op.execute(
            "UPDATE users SET username = SUBSTRING_INDEX(email, '@', 1)"
            " WHERE username IS NULL OR username = ''"
        )

        # Paksa NOT NULL setelah data terisi
        op.alter_column(
            "users",
            "username",
            existing_type=sa.String(100),
            nullable=False,
        )

        # Tambah unique constraint
        op.create_unique_constraint("uq_users_username", "users", ["username"])

    # Hapus kolom lama jika masih ada
    if "nim" in columns:
        op.drop_column("users", "nim")
    if "nip" in columns:
        op.drop_column("users", "nip")


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("users")}

    # Kembalikan kolom nim sebagai gantinya
    if "nim" not in columns:
        op.add_column(
            "users",
            sa.Column("nim", sa.String(50), nullable=True),
        )
        if "username" in columns:
            op.execute("UPDATE users SET nim = username")

    # Hapus unique constraint username
    try:
        op.drop_constraint("uq_users_username", "users", type_="unique")
    except Exception:
        pass

    # Hapus kolom username
    if "username" in columns:
        op.drop_column("users", "username")
