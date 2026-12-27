from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.notification import Notification
from app.models.user import User, UserRole
from app.schemas.notification import (
    ConfigureEmailCredentialsRequest,
    GmailStatusResponse,
    ManualTestEmailRequest,
    ManualTestEmailResponse,
    NotificationBatchSummary,
    NotificationProviderStatusResponse,
    NotificationResponse,
)
from app.services.notification_service import notification_service

router = APIRouter(prefix="/notifications", tags=["Reliable Event Notifications"])


@router.get(
    "",
    response_model=List[NotificationResponse],
    summary="List Operational Notifications",
    description="Lists notifications with filtering, pagination, and multi-tenant institution isolation.",
)
def list_notifications(
    channel: Optional[str] = Query(None, description="Filter by channel: EMAIL or SMS"),
    status_filter: Optional[str] = Query(None, description="Filter by status: QUEUED, ATTEMPTED, DELIVERED, FAILED, SIMULATED"),
    fdr_id: Optional[uuid.UUID] = Query(None, description="Filter by associated FDR ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=250),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Notification)

    # Multi-tenant isolation: Institutional staff only access their institution's notifications
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        if not current_user.institution_id:
            return []
        query = query.where(Notification.institution_id == current_user.institution_id)

    if channel:
        query = query.where(Notification.channel == channel.upper().strip())
    if status_filter:
        query = query.where(Notification.status == status_filter.upper().strip())
    if fdr_id:
        query = query.where(Notification.fdr_id == fdr_id)

    query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


@router.get(
    "/provider-status",
    response_model=NotificationProviderStatusResponse,
    summary="Get Notification Providers Diagnostic Status",
    description="Returns diagnostic health, simulation mode, and operational metrics of email and SMS connectors.",
)
def get_provider_status(
    current_user: User = Depends(get_current_user),
):
    return notification_service.get_provider_status()


@router.get(
    "/gmail-status",
    summary="Get Google Gmail API OAuth 2.0 Integration Status",
    description="Probes Gmail connection, OAuth authorization, sender address, and testing mode token validity.",
)
def get_gmail_status(
    current_user: User = Depends(get_current_user),
):
    from app.adapters.notification_adapter import get_email_provider

    provider = get_email_provider()
    if hasattr(provider, "check_health"):
        health = provider.check_health()
    else:
        health = {"status": "UNKNOWN", "provider": type(provider).__name__}
    return health


@router.post(
    "/send-test",
    response_model=ManualTestEmailResponse,
    summary="Send Real Demonstration Test Email",
    description="Dispatches a real email from the administrator Gmail account to the selected demo college.",
)
def send_test_email(
    payload: ManualTestEmailRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        result = notification_service.send_manual_test_email(
            db=db,
            institution_id=payload.institution_id,
            template_id=payload.template_id,
            target_contact=payload.target_contact,
            custom_note=payload.custom_note,
            custom_recipient=payload.custom_recipient,
            app_password=payload.app_password,
            actor=current_user,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Test email dispatch failed: {str(e)}",
        )


@router.post(
    "/configure-credentials",
    summary="Configure Real Gmail SMTP / App Password Credentials",
    description="Configures and persists the administrator's Google App Password for live demonstration dispatch.",
)
def configure_email_credentials(
    payload: ConfigureEmailCredentialsRequest,
    current_user: User = Depends(get_current_user),
):
    from app.core.config import settings
    clean_pw = payload.smtp_password.strip().replace(" ", "")
    settings.EMAIL_SMTP_PASSWORD = clean_pw
    settings.EMAIL_MODE = "real"
    settings.EMAIL_PROVIDER = "smtp"
    if payload.smtp_user:
        settings.EMAIL_SMTP_USER = payload.smtp_user.strip()
    if payload.sender_email:
        settings.EMAIL_FROM_ADDRESS = payload.sender_email.strip()
        settings.GMAIL_SENDER_EMAIL = payload.sender_email.strip()

    return {
        "status": "SUCCESS",
        "message": "Gmail SMTP credentials successfully updated in backend runtime.",
        "sender_email": settings.EMAIL_SMTP_USER,
        "mode": "REAL",
    }


@router.get(
    "/{id}",
    response_model=NotificationResponse,
    summary="Get Notification Detail",
)
def get_notification(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, id)
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification record not found.",
        )
    if notif.institution_id:
        enforce_institution_scope(current_user, notif.institution_id)

    return notif


@router.post(
    "/{id}/retry",
    response_model=NotificationResponse,
    summary="Manually Retry Failed Notification",
    description="Triggers an immediate bounded retry for an eligible failed notification with audit logging.",
)
def retry_notification(
    id: uuid.UUID,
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
    notif = db.get(Notification, id)
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification record not found.",
        )
    if notif.institution_id:
        enforce_institution_scope(current_user, notif.institution_id)

    try:
        updated = notification_service.retry_notification(db=db, notification_id=id, actor=current_user)
        db.commit()
        return updated
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/process-batch",
    response_model=NotificationBatchSummary,
    summary="Process Pending Notifications Batch",
    description="Executes a batch dispatch sweep for pending and retryable notifications under row-level database locking.",
)
def process_batch(
    batch_size: int = Query(50, ge=1, le=200),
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
    summary = notification_service.process_pending_batch(db=db, batch_size=batch_size)
    return NotificationBatchSummary(
        scanned_count=summary["scanned_count"],
        delivered_count=summary["delivered_count"],
        simulated_count=summary["simulated_count"],
        retried_count=summary["retried_count"],
        failed_count=summary["failed_count"],
    )


@router.post(
    "/trigger-institute/{fdr_id}",
    summary="Trigger Official Email & SMS to Respective Institution",
    description="Dispatches both Email (contact_email) and SMS (contact_phone) directly to the respective educational institution's official channels.",
)
def trigger_official_institute_alert(
    fdr_id: uuid.UUID,
    event_type: str = Query("OFFICIAL_INSTITUTE_ALERT", description="Notification event classification"),
    custom_note: Optional[str] = Query(None, description="Optional compliance directive note"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.fdr import FDRInstrument

    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    return notification_service.trigger_official_institute_communication(
        db=db,
        fdr=fdr,
        event_type=event_type,
        custom_note=custom_note,
        actor=current_user,
    )
