"""remove email verification fields

Revision ID: 20260503_000009
Revises: 20260503_000008
Create Date: 2026-05-03 12:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260503_000009'
down_revision = '20260503_000008'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('is_email_verified')
        batch_op.drop_column('email_otp')


def downgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_email_verified', sa.BOOLEAN(), nullable=False, server_default=sa.text('0')))
        batch_op.add_column(sa.Column('email_otp', sa.VARCHAR(length=10), nullable=True))
