"""create_policy_tables

Revision ID: b3f1a0e49d21
Revises: 280a30a65be0
Create Date: 2026-10-27 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3f1a0e49d21'
down_revision: Union[str, None] = '280a30a65be0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create policies table
    op.create_table(
        'policies',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('code', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='DRAFT', nullable=False),
        sa.Column('institution_id', sa.Uuid(), nullable=True),
        sa.Column('is_system', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('active_version_id', sa.Uuid(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_policies_code'), 'policies', ['code'], unique=True)
    op.create_index(op.f('ix_policies_category'), 'policies', ['category'], unique=False)
    op.create_index(op.f('ix_policies_status'), 'policies', ['status'], unique=False)
    op.create_index(op.f('ix_policies_institution_id'), 'policies', ['institution_id'], unique=False)

    # 2. Create policy_versions table
    op.create_table(
        'policy_versions',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('policy_id', sa.Uuid(), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='DRAFT', nullable=False),
        sa.Column('rules', sa.JSON(), nullable=False),
        sa.Column('rego_code', sa.Text(), nullable=False),
        sa.Column('change_summary', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Uuid(), nullable=False),
        sa.Column('approved_by', sa.Uuid(), nullable=True),
        sa.Column('activated_by', sa.Uuid(), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('effective_from', sa.DateTime(timezone=True), nullable=True),
        sa.Column('effective_to', sa.DateTime(timezone=True), nullable=True),
        sa.Column('test_results', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['activated_by'], ['users.id'], ),
        sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('policy_id', 'version_number', name='uq_policy_version_number'),
    )
    op.create_index(op.f('ix_policy_versions_policy_id'), 'policy_versions', ['policy_id'], unique=False)
    op.create_index(op.f('ix_policy_versions_status'), 'policy_versions', ['status'], unique=False)

    # 3. Add FK from policies.active_version_id -> policy_versions.id
    op.create_foreign_key(
        'fk_policy_active_version',
        'policies',
        'policy_versions',
        ['active_version_id'],
        ['id'],
        ondelete='SET NULL',
    )

    # 4. Create policy_evaluation_logs table
    op.create_table(
        'policy_evaluation_logs',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('policy_id', sa.Uuid(), nullable=True),
        sa.Column('version_number', sa.Integer(), nullable=True),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('actor_id', sa.Uuid(), nullable=True),
        sa.Column('target_type', sa.String(length=50), nullable=False),
        sa.Column('target_id', sa.String(length=100), nullable=True),
        sa.Column('decision', sa.String(length=30), nullable=False),
        sa.Column('reason_codes', sa.JSON(), nullable=False),
        sa.Column('matched_rules', sa.JSON(), nullable=True),
        sa.Column('input_context', sa.JSON(), nullable=True),
        sa.Column('output_details', sa.JSON(), nullable=True),
        sa.Column('latency_ms', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['policy_id'], ['policies.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_policy_evaluation_logs_policy_id'), 'policy_evaluation_logs', ['policy_id'], unique=False)
    op.create_index(op.f('ix_policy_evaluation_logs_category'), 'policy_evaluation_logs', ['category'], unique=False)
    op.create_index(op.f('ix_policy_evaluation_logs_actor_id'), 'policy_evaluation_logs', ['actor_id'], unique=False)
    op.create_index(op.f('ix_policy_evaluation_logs_target_id'), 'policy_evaluation_logs', ['target_id'], unique=False)
    op.create_index(op.f('ix_policy_evaluation_logs_decision'), 'policy_evaluation_logs', ['decision'], unique=False)
    op.create_index(op.f('ix_policy_evaluation_logs_created_at'), 'policy_evaluation_logs', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_policy_evaluation_logs_created_at'), table_name='policy_evaluation_logs')
    op.drop_index(op.f('ix_policy_evaluation_logs_decision'), table_name='policy_evaluation_logs')
    op.drop_index(op.f('ix_policy_evaluation_logs_target_id'), table_name='policy_evaluation_logs')
    op.drop_index(op.f('ix_policy_evaluation_logs_actor_id'), table_name='policy_evaluation_logs')
    op.drop_index(op.f('ix_policy_evaluation_logs_category'), table_name='policy_evaluation_logs')
    op.drop_index(op.f('ix_policy_evaluation_logs_policy_id'), table_name='policy_evaluation_logs')
    op.drop_table('policy_evaluation_logs')

    op.drop_constraint('fk_policy_active_version', 'policies', type_='foreignkey')
    op.drop_index(op.f('ix_policy_versions_status'), table_name='policy_versions')
    op.drop_index(op.f('ix_policy_versions_policy_id'), table_name='policy_versions')
    op.drop_table('policy_versions')

    op.drop_index(op.f('ix_policies_institution_id'), table_name='policies')
    op.drop_index(op.f('ix_policies_status'), table_name='policies')
    op.drop_index(op.f('ix_policies_category'), table_name='policies')
    op.drop_index(op.f('ix_policies_code'), table_name='policies')
    op.drop_table('policies')
