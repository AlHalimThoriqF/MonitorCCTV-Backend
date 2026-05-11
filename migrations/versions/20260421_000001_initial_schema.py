"""initial schema

Revision ID: 20260421_000001
Revises:
Create Date: 2026-04-21 11:30:00
"""

from alembic import op

import models  # noqa: F401
from core.database import Base

revision = "20260421_000001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

