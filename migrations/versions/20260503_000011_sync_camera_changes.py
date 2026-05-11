"""sync camera model changes

Revision ID: 20260503_000011
Revises: 20260503_000010
Create Date: 2026-05-03 12:40:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = '20260503_000011'
down_revision = '20260503_000010'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('cctv_cameras', schema=None) as batch_op:
        # Rename area_name to location
        batch_op.alter_column('area_name',
               new_column_name='location',
               existing_type=sa.String(length=120),
               nullable=False)
        
        # Rename camera_code to camera_name
        batch_op.alter_column('camera_code',
               new_column_name='camera_name',
               existing_type=sa.String(length=30),
               nullable=False)
        
        # Drop columns
        batch_op.drop_column('ip_address')
        batch_op.drop_column('position')


def downgrade():
    with op.batch_alter_table('cctv_cameras', schema=None) as batch_op:
        batch_op.add_column(sa.Column('position', sa.String(length=50), nullable=False))
        batch_op.add_column(sa.Column('ip_address', sa.String(length=45), nullable=False))
        
        # Rename camera_name back to camera_code
        batch_op.alter_column('camera_name',
               new_column_name='camera_code',
               existing_type=sa.String(length=30),
               nullable=False)
        
        # Rename location back to area_name
        batch_op.alter_column('location',
               new_column_name='area_name',
               existing_type=sa.String(length=120),
               nullable=False)
