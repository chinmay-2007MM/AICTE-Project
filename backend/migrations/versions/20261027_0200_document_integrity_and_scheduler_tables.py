"""document_integrity_and_scheduler_tables

Revision ID: c4e2b1f50e32
Revises: b3f1a0e49d21
Create Date: 2026-10-27 02:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4e2b1f50e32'
down_revision: Union[str, None] = 'b3f1a0e49d21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add document integrity columns to fdr_documents
    op.add_column('fdr_documents', sa.Column('hash_algorithm', sa.String(length=20), server_default='sha256', nullable=False))
    op.add_column('fdr_documents', sa.Column('integrity_status', sa.String(length=30), server_default='UNVERIFIED', nullable=False))
    op.add_column('fdr_documents', sa.Column('last_verified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('fdr_documents', sa.Column('integrity_remarks', sa.Text(), nullable=True))
    op.create_index(op.f('ix_fdr_documents_integrity_status'), 'fdr_documents', ['integrity_status'], unique=False)

    # 2. Create job_execution_history table
    op.create_table(
        'job_execution_history',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('job_id', sa.String(length=64), nullable=False),
        sa.Column('job_name', sa.String(length=255), nullable=False),
        sa.Column('status', sa.String(length=30), server_default='RUNNING', nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=True),
        sa.Column('items_scanned', sa.Integer(), server_default='0', nullable=False),
        sa.Column('items_processed', sa.Integer(), server_default='0', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('details', sa.JSON(), nullable=True),
        sa.Column('triggered_by', sa.String(length=100), server_default='SCHEDULED', nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_job_execution_history_job_id'), 'job_execution_history', ['job_id'], unique=False)
    op.create_index(op.f('ix_job_execution_history_status'), 'job_execution_history', ['status'], unique=False)
    op.create_index(op.f('ix_job_execution_history_started_at'), 'job_execution_history', ['started_at'], unique=False)
    op.create_index('ix_job_history_job_status', 'job_execution_history', ['job_id', 'status'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_job_history_job_status', table_name='job_execution_history')
    op.drop_index(op.f('ix_job_execution_history_started_at'), table_name='job_execution_history')
    op.drop_index(op.f('ix_job_execution_history_status'), table_name='job_execution_history')
    op.drop_index(op.f('ix_job_execution_history_job_id'), table_name='job_execution_history')
    op.drop_table('job_execution_history')

    op.drop_index(op.f('ix_fdr_documents_integrity_status'), table_name='fdr_documents')
    op.drop_column('fdr_documents', 'integrity_remarks')
    op.drop_column('fdr_documents', 'last_verified_at')
    op.drop_column('fdr_documents', 'integrity_status')
    op.drop_column('fdr_documents', 'hash_algorithm')

