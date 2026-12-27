from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.alert import MaturityAlert
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.institution import Institution
from app.models.notification import Notification
from app.models.scheduler import JobExecutionHistory
from app.models.user import User, UserRole
from app.schemas.scheduler import (
    FDRReminderHistoryResponse,
    JobHistoryListResponse,
    JobHistoryResponse,
    JobInfoResponse,
    MaturityItemResponse,
    MaturityOverviewResponse,
    MaturitySummaryCounts,
    RunJobResponse,
    SchedulerStatusResponse,
    TriggerInstituteNotificationRequest,
    TriggerInstituteNotificationResponse,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import notification_service
from app.services.scheduler_service import scheduler_service

router = APIRouter(tags=["Scheduler & Automation"])


# ============================================================================
# Scheduler Operational & Monitoring Endpoints
# ============================================================================

@router.get(
    "/scheduler/status",
    response_model=SchedulerStatusResponse,
    summary="Get Automation Scheduler Health & Status",
    description="Returns current APScheduler engine status, registered job count, worker PID, and uptime.",
)
def get_scheduler_status(
    current_user: User = Depends(get_current_user),
):
    return scheduler_service.get_status()


@router.get(
    "/scheduler/jobs",
    response_model=List[JobInfoResponse],
    summary="List Registered Automation Jobs",
    description="Returns all registered automation jobs with interval triggers, next scheduled execution, and last known status.",
)
def list_scheduler_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return scheduler_service.list_jobs(db=db)


@router.get(
    "/scheduler/jobs/history",
    response_model=JobHistoryListResponse,
    summary="Get Job Execution History",
    description="Retrieves paginated audit history of background job executions including durations and item counts.",
)
def get_job_history(
    job_id: Optional[str] = Query(None, description="Filter by job ID"),
    status: Optional[str] = Query(None, description="Filter by status (SUCCESS, FAILED, RUNNING, SKIPPED)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(JobExecutionHistory)

    if job_id:
        query = query.where(JobExecutionHistory.job_id == job_id.strip())
    if status:
        query = query.where(JobExecutionHistory.status == status.strip().upper())

    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total = db.execute(count_query).scalar() or 0

    # Paginated results
    offset = (page - 1) * page_size
    items_query = query.order_by(desc(JobExecutionHistory.started_at)).offset(offset).limit(page_size)
    records = list(db.execute(items_query).scalars().all())

    return {
        "items": records,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post(
    "/scheduler/jobs/{job_id}/run",
    response_model=RunJobResponse,
    summary="Trigger Job Manually (Admin / Approver / Verifier / Auditor)",
    description="Manually triggers an immediate execution of a registered automation job with multi-worker advisory locking.",
)
def run_job_manually(
    job_id: str,
    current_user: User = Depends(
        require_roles(
            UserRole.SYSTEM_ADMIN,
            UserRole.APPROVAL_OFFICER,
            UserRole.VERIFICATION_OFFICER,
            UserRole.AUDITOR,
        )
    ),
    db: Session = Depends(get_db),
):
    if job_id not in scheduler_service._jobs_registry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' is not registered in scheduler.",
        )

    record_audit_event(
        db=db,
        action="SCHEDULER_JOB_MANUAL_TRIGGER",
        target_type="scheduler_job",
        target_id=job_id,
        actor=current_user,
        event_metadata={"job_id": job_id, "triggered_by": current_user.email},
    )
    db.commit()

    result = scheduler_service.execute_job(
        job_id=job_id,
        triggered_by=f"USER:{current_user.email}",
        external_db=db,
    )

    return result


# ============================================================================
# Maturity Management & Overview Endpoints
# ============================================================================

@router.get(
    "/maturities",
    response_model=MaturityOverviewResponse,
    summary="Get Maturity Monitoring Overview",
    description="Returns FDR instruments categorized across upcoming maturity tiers, due today, and overdue status with tenant isolation.",
)
def get_maturities_overview(
    category: Optional[str] = Query(None, description="Category filter (UPCOMING_90, UPCOMING_60, UPCOMING_30, UPCOMING_15, DUE_TODAY, OVERDUE)"),
    institution_id: Optional[uuid.UUID] = Query(None, description="Filter by educational institution ID"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Enforce multi-tenant institution isolation
    scoped_inst_id = institution_id
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        scoped_inst_id = current_user.institution_id
        if not scoped_inst_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institution staff user is not associated with an institution.",
            )

    today = date.today()

    # Query all active, expiring, or matured instruments for calculations
    base_query = (
        select(
            FDRInstrument,
            Institution.institution_name,
            Institution.institution_code,
            Institution.contact_email,
            Institution.contact_phone,
        )
        .outerjoin(Institution, FDRInstrument.institution_id == Institution.id)
        .where(FDRInstrument.status.in_([FDRStatus.ACTIVE, FDRStatus.EXPIRING, FDRStatus.MATURED]))
    )

    if scoped_inst_id:
        base_query = base_query.where(FDRInstrument.institution_id == scoped_inst_id)

    all_rows = db.execute(base_query).all()

    # Pre-fetch latest notification delivery statuses per (fdr_id, channel)
    notif_rows = db.execute(
        select(Notification.fdr_id, Notification.channel, Notification.status)
        .where(Notification.fdr_id.is_not(None))
        .order_by(Notification.created_at.desc())
    ).all()
    fdr_channel_status: Dict[Tuple[uuid.UUID, str], str] = {}
    for nf_id, nf_ch, nf_st in notif_rows:
        if nf_id and (nf_id, nf_ch) not in fdr_channel_status:
            fdr_channel_status[(nf_id, nf_ch)] = nf_st

    # Compute category statistics and tag items
    summary = MaturitySummaryCounts()
    tagged_items: List[MaturityItemResponse] = []

    for fdr, inst_name, inst_code, contact_email, contact_phone in all_rows:
        days = (fdr.maturity_date - today).days

        item_cat = "ACTIVE"
        if days < 0:
            item_cat = "OVERDUE"
            summary.overdue += 1
        elif days == 0:
            item_cat = "DUE_TODAY"
            summary.due_today += 1
        elif 0 < days <= 15:
            item_cat = "UPCOMING_15"
            summary.upcoming_15 += 1
        elif 15 < days <= 30:
            item_cat = "UPCOMING_30"
            summary.upcoming_30 += 1
        elif 30 < days <= 60:
            item_cat = "UPCOMING_60"
            summary.upcoming_60 += 1
        elif 60 < days <= 90:
            item_cat = "UPCOMING_90"
            summary.upcoming_90 += 1

        if fdr.status in [FDRStatus.ACTIVE, FDRStatus.EXPIRING]:
            summary.total_active += 1

        # Check if item matches category filter
        if category:
            cat_upper = category.strip().upper()
            if cat_upper != item_cat:
                continue

        tagged_items.append(
            MaturityItemResponse(
                id=fdr.id,
                reference_number=fdr.reference_number,
                fdr_number=fdr.fdr_number,
                bank_name=fdr.bank_name,
                principal_amount=float(fdr.principal_amount),
                currency=fdr.currency or "INR",
                issue_date=fdr.issue_date,
                maturity_date=fdr.maturity_date,
                days_to_maturity=days,
                status=fdr.status.value,
                category=item_cat,
                institution_id=fdr.institution_id,
                institution_name=inst_name,
                institution_code=inst_code,
                official_email=contact_email,
                official_phone=contact_phone,
                email_status=fdr_channel_status.get((fdr.id, "EMAIL")),
                sms_status=fdr_channel_status.get((fdr.id, "SMS")),
            )
        )

    # Sort items by days_to_maturity ascending (most urgent first)
    tagged_items.sort(key=lambda x: x.days_to_maturity)

    # Apply pagination
    total = len(tagged_items)
    offset = (page - 1) * page_size
    paginated_items = tagged_items[offset : offset + page_size]

    return {
        "summary": summary,
        "items": paginated_items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get(
    "/fdrs/{fdr_id}/reminders",
    response_model=FDRReminderHistoryResponse,
    summary="Get FDR Reminder & Escalation History",
    description="Retrieves all scheduled maturity alerts and reminder notifications dispatched for a specific FDR.",
)
def get_fdr_reminder_history(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FDR instrument not found.",
        )

    enforce_institution_scope(current_user, fdr.institution_id)

    today = date.today()
    days = (fdr.maturity_date - today).days

    # Fetch maturity alerts
    alerts_query = (
        select(MaturityAlert)
        .where(MaturityAlert.fdr_id == fdr.id)
        .order_by(desc(MaturityAlert.created_at))
    )
    alerts = list(db.execute(alerts_query).scalars().all())

    # Fetch dispatched notifications
    notifs_query = (
        select(Notification)
        .where(Notification.fdr_id == fdr.id)
        .order_by(desc(Notification.created_at))
    )
    notifs = list(db.execute(notifs_query).scalars().all())

    alerts_data = [
        {
            "id": str(a.id),
            "alert_type": a.alert_type,
            "status": a.status,
            "due_date": a.due_date.isoformat(),
            "threshold_days": a.threshold_days,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts
    ]

    notifs_data = [
        {
            "id": str(n.id),
            "channel": n.channel,
            "recipient": n.recipient,
            "event_type": n.event_type,
            "subject": n.subject,
            "status": n.status,
            "attempt_count": n.attempt_count,
            "sent_at": n.sent_at.isoformat() if n.sent_at else None,
            "created_at": n.created_at.isoformat(),
        }
        for n in notifs
    ]

    return {
        "fdr_id": fdr.id,
        "fdr_number": fdr.fdr_number,
        "reference_number": fdr.reference_number,
        "maturity_date": fdr.maturity_date,
        "days_to_maturity": days,
        "alerts": alerts_data,
        "notifications": notifs_data,
    }


@router.post(
    "/scheduler/notify-institute/{fdr_id}",
    response_model=TriggerInstituteNotificationResponse,
    summary="Trigger Official Email & SMS to Respective Institution",
    description="Dispatches both Email (contact_email) and SMS (contact_phone) to the educational institution's official channels.",
)
def trigger_institute_official_notification(
    fdr_id: uuid.UUID,
    payload: Optional[TriggerInstituteNotificationRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="FDR instrument not found.",
        )

    enforce_institution_scope(current_user, fdr.institution_id)

    event_type = payload.event_type if payload else "OFFICIAL_INSTITUTE_ALERT"
    custom_note = payload.custom_note if payload else None

    result = notification_service.trigger_official_institute_communication(
        db=db,
        fdr=fdr,
        event_type=event_type,
        custom_note=custom_note,
        actor=current_user,
    )
    return result


