"""Auth/RBAC + audit foundation required before V3 claimed_by migration.
Revision ID: b103c40fb4d7
Revises: 44dca0c9ef51
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision = 'b103c40fb4d7'
down_revision = '44dca0c9ef51'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('pipeline_runs', sa.Column('dataset_hash', sa.String(64), nullable=True))
    op.add_column('pipeline_runs', sa.Column('code_version', sa.String(40), nullable=True))
    op.add_column('pipeline_runs', sa.Column('status', sa.String(20), server_default='completed', nullable=False))
    op.create_table('users',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('username',sa.String(50),nullable=False),sa.Column('email',sa.String(120)),sa.Column('password_hash',sa.String(255),nullable=False),sa.Column('status',sa.String(20),server_default='ACTIVE',nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now()),sa.Column('approved_at',sa.DateTime(timezone=True)),sa.Column('approved_by',sa.Integer()),sa.CheckConstraint("status IN ('PENDING','ACTIVE','REJECTED','DISABLED')",name='ck_users_status_valid'))
    op.create_index('ix_users_username','users',['username'],unique=True)
    op.create_index('ix_users_email','users',['email'],unique=True)
    op.create_table('roles',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('code',sa.String(30),nullable=False,unique=True),sa.Column('name',sa.String(100),nullable=False),sa.Column('description',sa.String(255)))
    op.create_table('permissions',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('code',sa.String(50),nullable=False,unique=True),sa.Column('resource',sa.String(50),nullable=False),sa.Column('action',sa.String(50),nullable=False),sa.Column('description',sa.String(255)))
    op.create_table('user_roles',sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),sa.Column('role_id',sa.Integer(),sa.ForeignKey('roles.id',ondelete='CASCADE'),primary_key=True))
    op.create_table('role_permissions',sa.Column('role_id',sa.Integer(),sa.ForeignKey('roles.id',ondelete='CASCADE'),primary_key=True),sa.Column('permission_id',sa.Integer(),sa.ForeignKey('permissions.id',ondelete='CASCADE'),primary_key=True))
    op.create_table('audit_logs',sa.Column('id',sa.BigInteger().with_variant(sa.Integer(),'sqlite'),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='SET NULL')),sa.Column('action',sa.String(50),nullable=False),sa.Column('resource',sa.String(50),nullable=False),sa.Column('resource_id',sa.String(50)),sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now()),sa.Column('ip_address',sa.String(45)),sa.Column('success',sa.Boolean(),nullable=False),sa.Column('request_id',sa.String(36)),sa.Column('endpoint',sa.String(255)),sa.Column('http_method',sa.String(10)),sa.Column('extra_data',sa.JSON().with_variant(JSONB(),'postgresql')))
    op.create_index('ix_audit_logs_user_id','audit_logs',['user_id'])
    op.create_index('ix_audit_logs_created_at','audit_logs',['created_at'])
    op.create_index('ix_audit_logs_resource','audit_logs',['resource','resource_id'])
    op.create_index('ix_audit_logs_request_id','audit_logs',['request_id'])
    op.add_column('customers',sa.Column('user_id',sa.Integer(),nullable=True))
    op.create_foreign_key('fk_customers_user_id','customers','users',['user_id'],['id'],ondelete='SET NULL')
    op.create_index('ix_customers_user_id','customers',['user_id'],unique=True)
    op.add_column('predictions',sa.Column('created_by',sa.Integer(),nullable=True))
    op.add_column('predictions',sa.Column('pipeline_run_id',sa.Integer(),nullable=True))
    op.add_column('predictions',sa.Column('model_version',sa.String(100)))
    op.create_foreign_key('fk_predictions_created_by','predictions','users',['created_by'],['id'],ondelete='SET NULL')
    op.create_foreign_key('fk_predictions_pipeline_run_id','predictions','pipeline_runs',['pipeline_run_id'],['id'],ondelete='SET NULL')
    op.create_index('ix_predictions_created_by','predictions',['created_by'])
    op.create_index('ix_predictions_pipeline_run_id','predictions',['pipeline_run_id'])
    op.create_check_constraint('ck_predictions_probability_range','predictions','probability_default >= 0 AND probability_default <= 1')
    op.create_check_constraint('ck_predictions_risk_level_range','predictions','risk_level >= 1 AND risk_level <= 5')

def downgrade():
    op.drop_constraint('ck_predictions_risk_level_range','predictions',type_='check')
    op.drop_constraint('ck_predictions_probability_range','predictions',type_='check')
    op.drop_index('ix_predictions_pipeline_run_id',table_name='predictions')
    op.drop_index('ix_predictions_created_by',table_name='predictions')
    op.drop_constraint('fk_predictions_pipeline_run_id','predictions',type_='foreignkey')
    op.drop_constraint('fk_predictions_created_by','predictions',type_='foreignkey')
    for c in ['model_version','pipeline_run_id','created_by']:op.drop_column('predictions',c)
    op.drop_index('ix_customers_user_id',table_name='customers')
    op.drop_constraint('fk_customers_user_id','customers',type_='foreignkey')
    op.drop_column('customers','user_id')
    for idx in ['ix_audit_logs_request_id','ix_audit_logs_resource','ix_audit_logs_created_at','ix_audit_logs_user_id']:
        op.drop_index(idx,table_name='audit_logs')
    for table in ['audit_logs','role_permissions','user_roles','permissions','roles','users']:op.drop_table(table)
    for c in ['status','code_version','dataset_hash']:op.drop_column('pipeline_runs',c)
