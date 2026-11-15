"""Optional applicant context, not used by the legacy model.

Revision ID: 0018_context
Revises: 0017_v4_monitor
"""
from alembic import op
import sqlalchemy as sa
revision = "0018_context"
down_revision = "0017_v4_monitor"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("predictions", sa.Column("applicant_context", sa.JSON(), nullable=True))

def downgrade():
    op.drop_column("predictions", "applicant_context")
