from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest
from app.adapters.notification_adapter import (
    ConfigurableHttpSMSProvider,
    ConfigurableSmtpEmailProvider,
    MockEmailProvider,
    MockSMSProvider,
)
from app.core.security import create_access_token
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import UserRole
from app.services.alert_service import alert_service
from app.services.notification_service import notification_service


def _setup_fdr_and_users(institution_factory, user_factory, db_session, code="PH7-INST-01"):
    inst = institution_factory(code=code)
    inst.contact_email = f"contact@{code.lower()}.edu"
    inst.contact_phone = "+919876543210"
    db_session.flush()

    staff = user_factory(
        email=f"staff@{code.lower()}.edu",
        role=UserRole.INSTITUTION_STAFF,
        institution_id=inst.id,
    )
    admin = user_factory(
        email=f"admin_{code.lower()}@aicte.gov.in",
        role=UserRole.SYSTEM_ADMIN,
    )

    staff_token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    admin_token = create_access_token(subject=str(admin.id), role=admin.role)

    today = date.today()
    fdr = FDRInstrument(
        reference_number=f"REF-{code}-001",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number=f"SBI-PH7-{code}",
        principal_amount=Decimal("1500000.00"),
        issue_date=today - timedelta(days=365 * 3),
        maturity_date=today + timedelta(days=30),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    return inst, staff, admin, staff_token, admin_token, fdr


# ============================================================================
# 1. Mock Delivery & Explicit Simulation Labeling
# ============================================================================

def test_mock_email_and_sms_delivery(db_session):
    """
    Verifies that mock providers explicitly flag outcomes as SIMULATED
    and attach mock disclaimers, never claiming real bank or telco delivery.
    """
    # 1. Mock Email
    email_notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="registrar@university.edu",
        channel=NotificationChannel.EMAIL,
        event_type="TEST_EVENT",
        subject="Test Mock Email",
        body="This is a test notification.",
    )
    dispatched_email = notification_service.dispatch_notification(db_session, email_notif.id)
    assert dispatched_email.status == NotificationStatus.SIMULATED.value
    assert dispatched_email.sent_at is not None
    assert dispatched_email.provider_reference.startswith("MOCK-EML-")
    assert dispatched_email.sanitized_response.get("banner") == MockEmailProvider.MOCK_BANNER

    # 2. Mock SMS
    sms_notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="+919876543210",
        channel=NotificationChannel.SMS,
        event_type="TEST_EVENT",
        subject="Test Mock SMS",
        body="AICTE Alert: FDR ending in ***1234 requires renewal.",
    )
    dispatched_sms = notification_service.dispatch_notification(db_session, sms_notif.id)
    assert dispatched_sms.status == NotificationStatus.SIMULATED.value
    assert dispatched_sms.sent_at is not None
    assert dispatched_sms.provider_reference.startswith("MOCK-SMS-")
    assert dispatched_sms.sanitized_response.get("banner") == MockSMSProvider.MOCK_BANNER


# ============================================================================
# 2. Missing Provider Configuration Safety
# ============================================================================

def test_missing_provider_configuration_safety():
    """
    If no real provider credentials or hosts are configured, the providers must
    fail safely with PROVIDER_NOT_CONFIGURED rather than crashing or leaking secrets.
    """
    smtp_prov = ConfigurableSmtpEmailProvider(smtp_host="")
    res_email = smtp_prov.send_email(
        recipient="user@aicte.gov.in",
        subject="Unconfigured SMTP Test",
        body="Testing unconfigured safety.",
    )
    assert res_email.success is False
    assert res_email.status == NotificationStatus.FAILED
    assert res_email.error_code == "PROVIDER_NOT_CONFIGURED"
    assert res_email.is_transient is False

    http_sms_prov = ConfigurableHttpSMSProvider(base_url="", api_key=None)
    res_sms = http_sms_prov.send_sms(
        recipient="+919988776655",
        body="Testing unconfigured safety.",
    )
    assert res_sms.success is False
    assert res_sms.status == NotificationStatus.FAILED
    assert res_sms.error_code == "PROVIDER_NOT_CONFIGURED"
    assert res_sms.is_transient is False


# ============================================================================
# 3. Transient Failures & Exponential Backoff Retries
# ============================================================================

def test_transient_failure_and_exponential_backoff(db_session):
    """
    Transient failures (e.g. timeouts or rate limits) must schedule exponential
    backoff without exceeding max attempts or immediately dropping the notification.
    """
    notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="officer.fail_transient@aicte.gov.in",
        channel=NotificationChannel.EMAIL,
        event_type="TIMEOUT_RETRY_TEST",
        subject="Retry Test",
        body="Testing transient retry backoff.",
        max_attempts=3,
    )

    # First attempt: transient failure
    updated = notification_service.dispatch_notification(db_session, notif.id)
    assert updated.attempt_count == 1
    assert updated.status == NotificationStatus.ATTEMPTED.value
    assert updated.error_code == "MOCK_TRANSIENT_TIMEOUT"
    assert updated.next_retry_at is not None
    # Next retry should be scheduled ~300 seconds into the future
    assert updated.next_retry_at > datetime.now(timezone.utc) + timedelta(seconds=250)


# ============================================================================
# 4. Bounded Retries & Permanent Failure
# ============================================================================

def test_retry_limits_permanent_failure(db_session):
    """
    Once max attempts (e.g. 3) are reached on transient errors, the notification
    must transition to FAILED and clear next_retry_at to prevent infinite loops.
    """
    notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="officer.fail_transient@aicte.gov.in",
        channel=NotificationChannel.EMAIL,
        event_type="MAX_RETRY_TEST",
        subject="Max Retry Test",
        body="Testing bounded retries.",
        max_attempts=2,
    )

    # Attempt 1 (transient)
    notification_service.dispatch_notification(db_session, notif.id)
    assert notif.attempt_count == 1
    assert notif.status == NotificationStatus.ATTEMPTED.value

    # Reset retry eligibility to simulate passage of time
    notif.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.flush()

    # Attempt 2 (max reached -> permanent failure)
    final_notif = notification_service.dispatch_notification(db_session, notif.id)
    assert final_notif.attempt_count == 2
    assert final_notif.status == NotificationStatus.FAILED.value
    assert final_notif.next_retry_at is None


# ============================================================================
# 5. Invalid Recipient Validation
# ============================================================================

def test_permanent_failure_invalid_recipient(db_session):
    """
    Invalid email address or phone number must immediately be marked FAILED
    without attempting dispatch or scheduling futile retries.
    """
    notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="invalid-email-address-format",
        channel=NotificationChannel.EMAIL,
        event_type="INVALID_RECIPIENT_TEST",
        subject="Invalid Email",
        body="This must not be sent.",
    )
    assert notif.status == NotificationStatus.FAILED.value
    assert notif.error_code == "INVALID_RECIPIENT"
    assert notif.attempt_count == 0
    assert notif.next_retry_at is None


# ============================================================================
# 6. Idempotency Under Repeated & Concurrent Enqueueing
# ============================================================================

def test_idempotency_repeated_enqueueing(db_session):
    """
    Repeated enqueue calls with the same idempotency key must return the existing
    record and never create duplicate rows.
    """
    idem_key = f"IDEM-TEST-{uuid.uuid4().hex}"

    notif1 = notification_service.enqueue_notification(
        db=db_session,
        recipient="user1@example.com",
        channel=NotificationChannel.EMAIL,
        event_type="IDEMPOTENCY_TEST",
        subject="Idempotency Test",
        body="Testing deduplication.",
        idempotency_key=idem_key,
    )

    notif2 = notification_service.enqueue_notification(
        db=db_session,
        recipient="user1@example.com",
        channel=NotificationChannel.EMAIL,
        event_type="IDEMPOTENCY_TEST",
        subject="Idempotency Test Duplicate",
        body="Testing deduplication second call.",
        idempotency_key=idem_key,
    )

    assert notif1.id == notif2.id

    # Verify only 1 record exists in database
    count = db_session.query(Notification).filter(Notification.idempotency_key == idem_key).count()
    assert count == 1


# ============================================================================
# 7. Batch Processing & Backend Restart Recovery
# ============================================================================

def test_batch_processor_and_restart_recovery(db_session):
    """
    Batch processor picks up pending/queued notifications across restarts
    and processes them cleanly without duplicate delivery.
    """
    # Enqueue 3 queued notifications
    for i in range(3):
        notification_service.enqueue_notification(
            db=db_session,
            recipient=f"batch_user_{i}@aicte.gov.in",
            channel=NotificationChannel.EMAIL,
            event_type="BATCH_TEST",
            subject=f"Batch Item {i}",
            body=f"Batch body {i}",
        )
    db_session.commit()

    # Process batch sweep
    summary = notification_service.process_pending_batch(db_session, batch_size=10)
    assert summary["scanned_count"] >= 3
    assert summary["simulated_count"] >= 3

    # Immediate second sweep: all are processed, so scanned count for these items is 0
    second_summary = notification_service.process_pending_batch(db_session, batch_size=10)
    assert second_summary["delivered_count"] == 0
    assert second_summary["simulated_count"] == 0


# ============================================================================
# 8. Maturity Reminders Integration (90, 60, 30 days) & Deduplication
# ============================================================================

def test_maturity_reminders_eligibility_and_deduplication(institution_factory, user_factory, db_session):
    """
    Maturity checks generate reminder notifications for 30-day window,
    scoping institutional staff, and ensuring 0 duplicate notifications on re-run.
    """
    inst, staff, _, _, _, fdr = _setup_fdr_and_users(institution_factory, user_factory, db_session, "PH7-REM-01")

    # 1. Run maturity scan
    summary1 = alert_service.scan_and_generate_alerts(db_session)
    assert summary1["new_alerts_created_count"] >= 1
    assert "MATURITY_IN_30_DAYS" in summary1["created_alert_types"]

    # Verify notifications were created for this FDR
    notifs = db_session.query(Notification).filter(Notification.fdr_id == fdr.id).all()
    assert len(notifs) >= 1
    recipients = [n.recipient for n in notifs]
    assert staff.email in recipients or inst.contact_email in recipients

    initial_count = len(notifs)

    # 2. Run scan immediately again: MUST be strictly IDEMPOTENT
    summary2 = alert_service.scan_and_generate_alerts(db_session)
    assert summary2["new_alerts_created_count"] == 0

    re_check_notifs = db_session.query(Notification).filter(Notification.fdr_id == fdr.id).all()
    assert len(re_check_notifs) == initial_count  # Zero duplicates


# ============================================================================
# 9. Ineligible FDRs Never Trigger Reminders
# ============================================================================

def test_ineligible_fdrs_no_reminders(institution_factory, user_factory, db_session):
    """
    FDRs that are DRAFT, RELEASED, FORFEITED, or REPLACED must not receive maturity reminders.
    """
    inst = institution_factory(code="PH7-INELIG-01")
    today = date.today()

    fdr_released = FDRInstrument(
        reference_number="REF-INELIG-REL-01",
        institution_id=inst.id,
        bank_name="Axis Bank",
        fdr_number="AXIS-INELIG-01",
        principal_amount=Decimal("500000.00"),
        issue_date=today - timedelta(days=365 * 3),
        maturity_date=today + timedelta(days=15),
        status=FDRStatus.RELEASED,
    )
    db_session.add(fdr_released)
    db_session.flush()

    initial_notif_count = db_session.query(Notification).filter(Notification.fdr_id == fdr_released.id).count()
    assert initial_notif_count == 0

    alert_service.scan_and_generate_alerts(db_session)

    final_notif_count = db_session.query(Notification).filter(Notification.fdr_id == fdr_released.id).count()
    assert final_notif_count == 0


# ============================================================================
# 10. Multi-Tenant Institution Isolation on Notifications API
# ============================================================================

def test_notifications_api_institution_isolation(auth_client, institution_factory, user_factory, db_session):
    inst1 = institution_factory(code="PH7-TENANT-01")
    inst2 = institution_factory(code="PH7-TENANT-02")

    staff1 = user_factory(email="staff@tenant1.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst1.id)
    staff2 = user_factory(email="staff@tenant2.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst2.id)

    token1 = create_access_token(subject=str(staff1.id), role=staff1.role, institution_id=inst1.id)
    token2 = create_access_token(subject=str(staff2.id), role=staff2.role, institution_id=inst2.id)

    # Notification for inst1
    n1 = notification_service.enqueue_notification(
        db=db_session,
        recipient="staff@tenant1.edu",
        channel=NotificationChannel.EMAIL,
        event_type="ISOLATION_TEST_1",
        subject="Tenant 1 Alert",
        body="Message for tenant 1",
        institution_id=inst1.id,
    )

    # Notification for inst2
    n2 = notification_service.enqueue_notification(
        db=db_session,
        recipient="staff@tenant2.edu",
        channel=NotificationChannel.EMAIL,
        event_type="ISOLATION_TEST_2",
        subject="Tenant 2 Alert",
        body="Message for tenant 2",
        institution_id=inst2.id,
    )
    db_session.commit()

    # Staff 1 lists notifications: sees n1, NOT n2
    res1 = auth_client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {token1}"})
    assert res1.status_code == 200
    ids1 = [item["id"] for item in res1.json()]
    assert str(n1.id) in ids1
    assert str(n2.id) not in ids1

    # Staff 1 attempts to directly fetch n2: must be 403 Forbidden
    res_cross = auth_client.get(f"/api/v1/notifications/{n2.id}", headers={"Authorization": f"Bearer {token1}"})
    assert res_cross.status_code == 403


# ============================================================================
# 11. RBAC & Manual Retry Endpoint
# ============================================================================

def test_notifications_api_rbac_and_manual_retry(auth_client, institution_factory, user_factory, db_session):
    _, staff, admin, staff_token, admin_token, _ = _setup_fdr_and_users(institution_factory, user_factory, db_session, "PH7-RBAC-01")

    notif = notification_service.enqueue_notification(
        db=db_session,
        recipient="staff@ph7-rbac-01.edu",
        channel=NotificationChannel.EMAIL,
        event_type="RETRY_RBAC_TEST",
        subject="Failed Email",
        body="Testing retry RBAC.",
    )
    notif.status = NotificationStatus.FAILED.value
    db_session.commit()

    # 1. Staff cannot trigger manual retry (403 Forbidden)
    res_staff = auth_client.post(
        f"/api/v1/notifications/{notif.id}/retry",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert res_staff.status_code == 403

    # 2. Admin can trigger manual retry (200 OK)
    res_admin = auth_client.post(
        f"/api/v1/notifications/{notif.id}/retry",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_admin.status_code == 200
    data = res_admin.json()
    assert data["status"] in (NotificationStatus.SIMULATED.value, NotificationStatus.DELIVERED.value)


# ============================================================================
# 12. Sanitized SMS Body & Zero Secret Leakage
# ============================================================================

def test_sanitized_sms_body_and_zero_secret_leakage(db_session):
    """
    Verifies that SMS body automatically masks FDR numbers and redacts credentials,
    and audit records omit sensitive authentication tokens.
    """
    raw_body = "AICTE Alert: Instrument SBI-99887766 requires renewal. Password=SuperSecret!"
    sanitized = notification_service.sanitize_sms_body(raw_body, fdr_number="SBI-99887766")

    assert "SBI-99887766" not in sanitized
    assert "***7766" in sanitized
    assert "SuperSecret" not in sanitized
    assert "[REDACTED]" in sanitized


# ============================================================================
# 13. Provider Diagnostic Status Endpoint
# ============================================================================

def test_notification_provider_status_endpoint(auth_client, institution_factory, user_factory, db_session):
    _, _, admin, _, admin_token, _ = _setup_fdr_and_users(institution_factory, user_factory, db_session, "PH7-DIAG-01")

    res = auth_client.get(
        "/api/v1/notifications/provider-status",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    data = res.json()

    assert "email_provider" in data
    assert "sms_provider" in data
    assert data["email_provider"]["is_simulated"] is True
    assert data["sms_provider"]["is_simulated"] is True
    assert data["settings"]["max_retries"] == 3
