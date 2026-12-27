"""create_notifications_table

Revision ID: 280a30a65be0
Revises: 507790d6c8e2
Create Date: 2026-10-25 09:25:36.964281

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '280a30a65be0'
down_revision: Union[str, None] = '507790d6c8e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'notifications',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('fdr_id', sa.Uuid(), nullable=True),
        sa.Column('institution_id', sa.Uuid(), nullable=True),
        sa.Column('recipient', sa.String(length=255), nullable=False),
        sa.Column('channel', sa.String(length=20), nullable=False),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('subject', sa.String(length=255), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='QUEUED', nullable=False),
        sa.Column('attempt_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('max_attempts', sa.Integer(), server_default='3', nullable=False),
        sa.Column('idempotency_key', sa.String(length=128), nullable=False),
        sa.Column('provider_type', sa.String(length=50), server_default='MOCK', nullable=False),
        sa.Column('provider_reference', sa.String(length=100), nullable=True),
        sa.Column('error_code', sa.String(length=50), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('sanitized_response', sa.JSON(), nullable=True),
        sa.Column('next_retry_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['fdr_id'], ['fdr_instruments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['institution_id'], ['institutions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('idempotency_key', name='uq_notification_idempotency_key')
    )
    op.create_index('ix_notifications_fdr_id', 'notifications', ['fdr_id'])
    op.create_index('ix_notifications_institution_id', 'notifications', ['institution_id'])
    op.create_index('ix_notifications_recipient', 'notifications', ['recipient'])
    op.create_index('ix_notifications_channel', 'notifications', ['channel'])
    op.create_index('ix_notifications_event_type', 'notifications', ['event_type'])
    op.create_index('ix_notifications_status', 'notifications', ['status'])
    op.create_index('ix_notifications_idempotency_key', 'notifications', ['idempotency_key'])
    op.create_index('ix_notifications_status_next_retry', 'notifications', ['status', 'next_retry_at'])
    op.create_index('ix_notifications_created_at', 'notifications', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_notifications_created_at', table_name='notifications')
    op.drop_index('ix_notifications_status_next_retry', table_name='notifications')
    op.drop_index('ix_notifications_idempotency_key', table_name='notifications')
    op.drop_index('ix_notifications_status', table_name='notifications')
    op.drop_index('ix_notifications_event_type', table_name='notifications')
    op.drop_index('ix_notifications_channel', table_name='notifications')
    op.drop_index('ix_notifications_recipient', table_name='notifications')
    op.drop_index('ix_notifications_institution_id', table_name='notifications')
    op.drop_index('ix_notifications_fdr_id', table_name='notifications')
    op.drop_table('notifications')
