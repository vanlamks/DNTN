"""V19-V21: bảng segmentation_reports và cột predictions.ensemble (PD1/PD2/PD cuối).

Revision ID: 0019_ensemble
Revises: 0018_context
"""
from alembic import op
import sqlalchemy as sa

revision = "0019_ensemble"
down_revision = "0018_context"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("predictions", sa.Column("ensemble", sa.JSON(), nullable=True))
    op.create_table(
        "segmentation_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("n_train", sa.Integer(), nullable=False),
        sa.Column("n_features", sa.Integer(), nullable=False),
        sa.Column("n_components", sa.Integer(), nullable=False),
        sa.Column("chosen_space", sa.String(10), nullable=False),
        sa.Column("silhouette_pca", sa.Float(), nullable=False),
        sa.Column("silhouette_raw", sa.Float(), nullable=False),
        sa.Column("ari", sa.Float(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_segmentation_reports_seed", "segmentation_reports", ["seed"])
    op.create_index("ix_segmentation_reports_created_at", "segmentation_reports", ["created_at"])


def downgrade():
    op.drop_index("ix_segmentation_reports_created_at", table_name="segmentation_reports")
    op.drop_index("ix_segmentation_reports_seed", table_name="segmentation_reports")
    op.drop_table("segmentation_reports")
    op.drop_column("predictions", "ensemble")
