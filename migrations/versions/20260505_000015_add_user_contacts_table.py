"""add user_contacts table

Revision ID: 20260505_000015
Revises: 20260505_000014
Create Date: 2026-05-05 15:15:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260505_000015'
down_revision = '20260505_000014'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('user_contacts',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=100), nullable=False),
    sa.Column('contact', sa.JSON(), nullable=True),
    sa.Column('today_status', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.username'], ondelete='CASCADE', onupdate='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id')
    )


def downgrade():
    op.drop_table('user_contacts')
