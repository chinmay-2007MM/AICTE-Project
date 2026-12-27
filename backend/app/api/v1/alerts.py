from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.alert import MaturityAlert
from app.models.fdr import FDRInstrument
from app.models.user import User, UserRole
from app.schemas.alert import AlertResponse, AlertRunSummary
from app.services.alert_service import alert_service

router = APIRouter(prefix="/alerts", tags=["Maturity & Validity Alerts"])


@router.get(
    "",
    response_model=List[AlertResponse],
    summary="List Maturity Alerts",
)
def list_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status_filter: str = Query("PENDING", description="Filter by alert status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(MaturityAlert).join(FDRInstrument, MaturityAlert.fdr_id == FDRInstrument.id)

    # Scoping
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        if not current_user.institution_id:
            return []
        query = query.where(FDRInstrument.institution_id == current_user.institution_id)

    if status_filter:
        query = query.where(MaturityAlert.status == status_filter)

    query = query.order_by(MaturityAlert.due_date.asc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


@router.post(
    "/run-check",
    response_model=AlertRunSummary,
    summary="Execute On-Demand Maturity Check Job",
    description="Scans active and expiring FDR instruments, updates lifecycle states, and generates alerts idempotently.",
)
def trigger_maturity_check(
    current_user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.APPROVAL_OFFICER, UserRole.VERIFICATION_OFFICER, UserRole.AUDITOR)),
    db: Session = Depends(get_db),
):
    summary = alert_service.scan_and_generate_alerts(db=db)
    db.commit()
    return AlertRunSummary(
        reference_date=summary["reference_date"],
        scanned_instruments_count=summary["scanned_instruments_count"],
        new_alerts_created_count=summary["new_alerts_created_count"],
        status_transitions_count=summary["status_transitions_count"],
        created_alert_types=summary["created_alert_types"],
    )
