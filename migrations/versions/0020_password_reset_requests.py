"""V44: bảng password_reset_requests (yêu cầu đặt lại mật khẩu chờ ADMIN xử lý).

Revision ID: 0020_pwreset
Revises: 0019_ensemble
"""
from alembic import op
import sqlalchemy as sa

revision = "0020_pwreset"
down_revision = "0019_ensemble"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "password_reset_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("contact_phone", sa.String(30), nullable=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="PENDING"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("handled_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('PENDING','DONE','DISMISSED')", name="ck_pwreset_status_valid"),
    )
    op.create_index("ix_pwreset_user_id", "password_reset_requests", ["user_id"])
    op.create_index("ix_pwreset_status_created", "password_reset_requests", ["status", "created_at"])


def downgrade():
    op.drop_table("password_reset_requests")
