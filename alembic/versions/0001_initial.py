"""Initial schema with tenant-bound usage and billing indexes.

Revision ID: 0001
Revises:
"""
from alembic import op
from app.db import Base
import app.models
revision='0001'
down_revision=None
branch_labels=None
depends_on=None

def upgrade():
    # This versioned migration installs the complete initial schema.
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
