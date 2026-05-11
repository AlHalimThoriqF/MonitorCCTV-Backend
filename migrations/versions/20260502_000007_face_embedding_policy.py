"""add face embedding policy fields

Revision ID: 20260502_000007
Revises: 20260501_000006
Create Date: 2026-05-02 19:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260502_000007"
down_revision = "20260501_000006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "face_embeddings",
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="original"),
    )
    op.add_column(
        "face_embeddings",
        sa.Column("quality_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "face_embeddings",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.execute(
        sa.text(
            """
            UPDATE face_embeddings
            SET source_type = 'original', is_active = true
            WHERE source_type IS NULL OR is_active IS NULL
            """
        )
    )

    op.alter_column("face_embeddings", "source_type", server_default=None)
    op.alter_column("face_embeddings", "is_active", server_default=None)


def downgrade() -> None:
    op.drop_column("face_embeddings", "is_active")
    op.drop_column("face_embeddings", "quality_score")
    op.drop_column("face_embeddings", "source_type")
