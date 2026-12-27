from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models.audit import AuditEvent
from app.models.user import User, UserRole
from app.schemas.audit import AuditEventResponse, AuditVerificationResponse
from app.services.audit_service import verify_audit_chain

router = APIRouter(prefix="/audit-events", tags=["Audit Trail & Tamper Evidence"])


@router.get(
    "",
    response_model=List[AuditEventResponse],
    summary="List Audit Trail Events",
    description="Returns append-only audit trail records. Accessible to central administrative and audit stakeholders.",
)
def list_audit_events(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    current_user: User = Depends(
        require_roles(
            UserRole.SYSTEM_ADMIN,
            UserRole.AUDITOR,
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
        )
    ),
    db: Session = Depends(get_db),
):
    query = select(AuditEvent)
    if action:
        query = query.where(AuditEvent.action == action.strip())
    if target_type:
        query = query.where(AuditEvent.target_type == target_type.strip())
    if target_id:
        query = query.where(AuditEvent.target_id == target_id.strip())

    query = query.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


@router.post(
    "/verify-chain",
    response_model=AuditVerificationResponse,
    summary="Verify Tamper-Evident Audit Hash Chain",
    description="Cryptographically recomputes all event hashes and links to detect any unauthorized data modifications.",
)
def verify_chain(
    current_user: User = Depends(
        require_roles(
            UserRole.SYSTEM_ADMIN,
            UserRole.AUDITOR,
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
        )
    ),
    db: Session = Depends(get_db),
):
    result = verify_audit_chain(db)
    return AuditVerificationResponse(
        is_valid=result["is_valid"],
        total_events=result["total_events"],
        chain_status=result["chain_status"],
        latest_hash=result.get("latest_hash"),
        tampered_event_id=result.get("tampered_event_id"),
        tampered_event_index=result.get("tampered_event_index"),
        action=result.get("action"),
        error=result.get("error"),
        message=result.get("message"),
    )
