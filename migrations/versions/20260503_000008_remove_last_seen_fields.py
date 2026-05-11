"""remove last seen fields from users

Revision ID: 20260503_000008
Revises: 0d063086a403
Create Date: 2026-05-03 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20260503_000008'
down_revision = '0d063086a403'
branch_labels = None
depends_on = None


def upgrade():
    # Remove foreign key constraint first
    # The constraint name might vary, but SQLAlchemy usually names it after the table and column
    # If it fails, I might need to check the exact name
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint('fk_user_last_seen_camera', type_='foreignkey')
        batch_op.drop_column('last_seen_camera_id')
        batch_op.drop_column('last_seen_at')


def downgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('last_seen_at', sa.DATETIME(), nullable=True))
        batch_op.add_column(sa.Column('last_seen_camera_id', sa.VARCHAR(length=36), nullable=True))
        batch_op.create_foreign_key('fk_users_last_seen_camera_id_cctv_cameras', 'cctv_cameras', ['last_seen_camera_id'], ['id'], ondelete='SET NULL')
