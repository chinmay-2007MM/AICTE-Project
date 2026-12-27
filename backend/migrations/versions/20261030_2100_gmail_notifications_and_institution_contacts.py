"""gmail_notifications_and_institution_contacts

Revision ID: d5f3a2c61b40
Revises: c4e2b1f50e32
Create Date: 2026-10-30 21:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5f3a2c61b40'
down_revision: Union[str, None] = 'c4e2b1f50e32'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add contact and notification preferences to institutions table
    op.add_column('institutions', sa.Column('accounts_officer_email', sa.String(length=255), nullable=True, comment='Official Accounts Officer email address for financial and FDR notices'))
    op.add_column('institutions', sa.Column('principal_email', sa.String(length=255), nullable=True, comment='Principal / Director official institutional email address'))
    op.add_column('institutions', sa.Column('email_notification_enabled', sa.Boolean(), server_default='true', nullable=False, comment='Master toggle enabling/disabling automated email notifications for this college'))
    op.add_column('institutions', sa.Column('sms_notification_enabled', sa.Boolean(), server_default='false', nullable=False, comment='Toggle enabling/disabling SMS notifications for this college'))
    op.add_column('institutions', sa.Column('contact_verification_status', sa.String(length=30), server_default='VERIFIED', nullable=False, comment='Contact verification state: VERIFIED, PENDING_VERIFICATION, UNVERIFIED'))

    # 2. Add Gmail & Template tracking fields to notifications table
    op.add_column('notifications', sa.Column('sender_email', sa.String(length=255), nullable=True, comment='Authorized sender email address used for dispatch (e.g. administrator Gmail)'))
    op.add_column('notifications', sa.Column('html_body', sa.Text(), nullable=True, comment='MIME HTML message body for email delivery'))
    op.add_column('notifications', sa.Column('template_id', sa.String(length=100), nullable=True, comment='Template identifier used to format notification'))
    op.add_column('notifications', sa.Column('template_version', sa.String(length=20), server_default='v1.0', nullable=True, comment='Version tag of the rendered template'))
    op.create_index(op.f('ix_notifications_template_id'), 'notifications', ['template_id'], unique=False)

    # 3. Alter status column length to 30 for ACCEPTED_BY_GMAIL
    op.alter_column('notifications', 'status', existing_type=sa.String(length=20), type_=sa.String(length=30))


def downgrade() -> None:
    op.drop_index(op.f('ix_notifications_template_id'), table_name='notifications')
    op.alter_column('notifications', 'status', existing_type=sa.String(length=30), type_=sa.String(length=20))
    op.drop_column('notifications', 'template_version')
    op.drop_column('notifications', 'template_id')
    op.drop_column('notifications', 'html_body')
    op.drop_column('notifications', 'sender_email')

    op.drop_column('institutions', 'contact_verification_status')
    op.drop_column('institutions', 'sms_notification_enabled')
    op.drop_column('institutions', 'email_notification_enabled')
    op.drop_column('institutions', 'principal_email')
    op.drop_column('institutions', 'accounts_officer_email')

