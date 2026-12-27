"""harden_workflow_constraints

Revision ID: 507790d6c8e2
Revises: 3fdee9c88a4c
Create Date: 2026-10-25 07:38:55.171463

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '507790d6c8e2'
down_revision: Union[str, None] = '3fdee9c88a4c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Renewal links constraints: each FDR can only have one predecessor and one successor, and cannot self-link
    op.create_unique_constraint('uq_renewal_prior_fdr', 'renewal_links', ['prior_fdr_id'])
    op.create_unique_constraint('uq_renewal_successor_fdr', 'renewal_links', ['successor_fdr_id'])
    op.create_check_constraint('ck_renewal_no_self_link', 'renewal_links', 'prior_fdr_id != successor_fdr_id')

    # 2. Prevent concurrent duplicate active release requests for the same FDR
    op.execute(
        "CREATE UNIQUE INDEX uq_release_pending_per_fdr ON release_requests (fdr_id) "
        "WHERE status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED');"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_release_pending_per_fdr;")
    op.drop_constraint('ck_renewal_no_self_link', 'renewal_links', type_='check')
    op.drop_constraint('uq_renewal_successor_fdr', 'renewal_links', type_='unique')
    op.drop_constraint('uq_renewal_prior_fdr', 'renewal_links', type_='unique')

