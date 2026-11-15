"""Version 17: calibration, model tracking, distribution and fairness.

Revision ID: 0017_v4_monitor
Revises: 3f74a1bbcc26
"""
from alembic import op
import sqlalchemy as sa

revision = "0017_v4_monitor"
down_revision = "3f74a1bbcc26"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("pipeline_runs", sa.Column("feature_version", sa.String(80)))
    op.add_column("pipeline_runs", sa.Column("config", sa.JSON()))
    op.add_column("pipeline_runs", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()))
    for name, typ in [("feature_version",sa.String(80)), ("pd_raw",sa.Float()),
                      ("pd_calibrated",sa.Float()), ("risk_scale_version",sa.String(50)),
                      ("all_model_results",sa.JSON())]:
        op.add_column("predictions", sa.Column(name, typ))
    op.add_column("segment_profiles", sa.Column("label",sa.String(150)))
    op.add_column("segment_profiles", sa.Column("risk_rank",sa.Integer()))
    op.create_table("model_artifacts",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("run_id",sa.Integer(),sa.ForeignKey("pipeline_runs.id",ondelete="CASCADE"),nullable=False),sa.Column("algorithm",sa.String(50),nullable=False),sa.Column("strategy",sa.String(50),nullable=False),sa.Column("file_path",sa.String(512),nullable=False),sa.Column("sha256",sa.String(64),nullable=False),sa.Column("feature_version",sa.String(80),nullable=False),sa.Column("library_versions",sa.JSON()),sa.Column("is_active",sa.Boolean(),server_default=sa.false(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now()))
    op.create_index("ix_model_artifacts_run_id","model_artifacts",["run_id"])
    op.create_table("model_calibration",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("run_id",sa.Integer(),sa.ForeignKey("pipeline_runs.id",ondelete="CASCADE"),nullable=False),sa.Column("algorithm",sa.String(50),nullable=False),sa.Column("strategy",sa.String(50),nullable=False),sa.Column("bin_low",sa.Float(),nullable=False),sa.Column("bin_high",sa.Float(),nullable=False),sa.Column("n",sa.Integer(),nullable=False),sa.Column("mean_pd",sa.Float()),sa.Column("observed_rate",sa.Float()))
    op.create_index("ix_model_calibration_run_id","model_calibration",["run_id"])
    op.create_table("score_distribution",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("run_id",sa.Integer(),sa.ForeignKey("pipeline_runs.id",ondelete="CASCADE"),nullable=False),sa.Column("algorithm",sa.String(50),nullable=False),sa.Column("level",sa.Integer(),nullable=False),sa.Column("n",sa.Integer(),nullable=False),sa.Column("pct",sa.Float(),nullable=False),sa.Column("observed_default_rate",sa.Float()))
    op.create_index("ix_score_distribution_run_id","score_distribution",["run_id"])
    op.create_table("group_metrics",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("run_id",sa.Integer(),sa.ForeignKey("pipeline_runs.id",ondelete="CASCADE"),nullable=False),sa.Column("algorithm",sa.String(50),nullable=False),sa.Column("group_name",sa.String(80),nullable=False),sa.Column("group_value",sa.String(80),nullable=False),sa.Column("n",sa.Integer(),nullable=False),sa.Column("observed_rate",sa.Float()),sa.Column("mean_pd",sa.Float()),sa.Column("auc",sa.Float()),sa.Column("pct_level_4_5",sa.Float()))
    op.create_index("ix_group_metrics_run_id","group_metrics",["run_id"])

def downgrade():
    for table in ["group_metrics","score_distribution","model_calibration","model_artifacts"]:
        op.drop_index(f"ix_{table}_run_id",table_name=table)
        op.drop_table(table)
    for name in ["risk_rank","label"]: op.drop_column("segment_profiles",name)
    for name in ["all_model_results","risk_scale_version","pd_calibrated","pd_raw","feature_version"]: op.drop_column("predictions",name)
    for name in ["is_active","config","feature_version"]: op.drop_column("pipeline_runs",name)
