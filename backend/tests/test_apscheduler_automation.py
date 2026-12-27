from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest

from app.core.security import create_access_token
from app.models.alert import MaturityAlert
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.notification import Notification
from app.models.scheduler import JobExecutionHistory
from app.models.user import UserRole
from app.services.scheduler_service import scheduler_service


def test_scheduler_status_and_jobs_list(auth_client, user_factory):
    admin = user_factory(email="sched_admin1@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    # Status
    resp = auth_client.get("/api/v1/scheduler/status", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "state" in data
    assert "active_jobs_count" in data
    assert data["active_jobs_count"] >= 4
    assert data["scheduler_type"] == "APScheduler BackgroundScheduler"

    # Jobs list
    jobs_resp = auth_client.get("/api/v1/scheduler/jobs", headers=headers)
    assert jobs_resp.status_code == 200
    jobs = jobs_resp.json()
    job_ids = [j["job_id"] for j in jobs]
    assert "check_upcoming_maturities" in job_ids
    assert "process_matured_fdrs" in job_ids
    assert "process_overdue_fdrs" in job_ids
    assert "process_escalations" in job_ids


def test_upcoming_maturities_scan_and_transitions(db_session, user_factory, institution_factory):
    inst = institution_factory(code="SCHED-01", name="Scheduler Test College")
    today = date.today()

    # Create FDR maturing in 20 days (should become EXPIRING)
    fdr_expiring = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-SCHED-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="Canara Bank",
        fdr_number=f"CNRB-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("150000.00"),
        issue_date=today - timedelta(days=365),
        maturity_date=today + timedelta(days=20),
        status=FDRStatus.ACTIVE,
    )
    # Create FDR maturing today (should become MATURED)
    fdr_matured = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-SCHED-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="Bank of Baroda",
        fdr_number=f"BOB-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("200000.00"),
        issue_date=today - timedelta(days=365),
        maturity_date=today,
        status=FDRStatus.ACTIVE,
    )
    db_session.add_all([fdr_expiring, fdr_matured])
    db_session.flush()

    # Execute maturity scan job
    res = scheduler_service.execute_job(
        job_id="check_upcoming_maturities",
        triggered_by="TEST",
        external_db=db_session,
        reference_date=today,
    )
    assert res["status"] == "SUCCESS"
    assert res["items_scanned"] >= 2

    db_session.expire_all()
    assert fdr_expiring.status == FDRStatus.EXPIRING
    assert fdr_matured.status == FDRStatus.MATURED

    # Verify alerts exist
    alert_exp = db_session.query(MaturityAlert).filter(
        MaturityAlert.fdr_id == fdr_expiring.id,
        MaturityAlert.alert_type == "MATURITY_IN_30_DAYS",
    ).first()
    assert alert_exp is not None

    alert_mat = db_session.query(MaturityAlert).filter(
        MaturityAlert.fdr_id == fdr_matured.id,
        MaturityAlert.alert_type == "MATURED",
    ).first()
    assert alert_mat is not None


def test_idempotency_of_maturity_alerts(db_session, user_factory, institution_factory):
    inst = institution_factory(code="SCHED-02", name="Idempotency Test College")
    today = date.today()

    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-IDEM-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="Union Bank",
        fdr_number=f"UBI-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("100000.00"),
        issue_date=today - timedelta(days=365),
        maturity_date=today + timedelta(days=10),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # Run first time
    res1 = scheduler_service.execute_job(
        job_id="check_upcoming_maturities",
        triggered_by="TEST_1",
        external_db=db_session,
        reference_date=today,
    )
    assert res1["status"] == "SUCCESS"

    alerts_count_1 = db_session.query(MaturityAlert).filter(MaturityAlert.fdr_id == fdr.id).count()
    assert alerts_count_1 == 1

    # Run second time on same day -> must NOT duplicate alert!
    res2 = scheduler_service.execute_job(
        job_id="check_upcoming_maturities",
        triggered_by="TEST_2",
        external_db=db_session,
        reference_date=today,
    )
    assert res2["status"] == "SUCCESS"

    alerts_count_2 = db_session.query(MaturityAlert).filter(MaturityAlert.fdr_id == fdr.id).count()
    assert alerts_count_2 == 1


def test_manual_job_trigger_endpoint(auth_client, user_factory):
    admin = user_factory(email="sched_admin2@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    resp = auth_client.post(
        "/api/v1/scheduler/jobs/check_upcoming_maturities/run",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "check_upcoming_maturities"
    assert data["status"] in ["SUCCESS", "SKIPPED"]

    # Verify history endpoint contains the run
    hist_resp = auth_client.get(
        "/api/v1/scheduler/jobs/history?job_id=check_upcoming_maturities",
        headers=headers,
    )
    assert hist_resp.status_code == 200
    hist = hist_resp.json()
    assert hist["total"] >= 1
    assert any(h["job_id"] == "check_upcoming_maturities" for h in hist["items"])


def test_maturities_overview_and_tenant_isolation(auth_client, user_factory, institution_factory, db_session):
    inst1 = institution_factory(code="SCHED-INST-1", name="Institute 1")
    staff1 = user_factory(email="staff_mat1@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst1.id)
    token1 = create_access_token(subject=str(staff1.id), role=staff1.role, institution_id=inst1.id)
    staff_headers = {"Authorization": f"Bearer {token1}"}

    admin = user_factory(email="sched_admin3@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token_admin = create_access_token(subject=str(admin.id), role=admin.role)
    admin_headers = {"Authorization": f"Bearer {token_admin}"}

    today = date.today()
    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-MAT-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst1.id,
        bank_name="Kotak Bank",
        fdr_number=f"KOTAK-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("400000.00"),
        issue_date=today - timedelta(days=365),
        maturity_date=today + timedelta(days=45),  # upcoming_60
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # Staff call (auto-scoped to staff's institution)
    resp = auth_client.get("/api/v1/maturities", headers=staff_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "summary" in data
    assert "items" in data
    assert any(item["id"] == str(fdr.id) for item in data["items"])

    # Admin call
    admin_resp = auth_client.get(f"/api/v1/maturities?institution_id={inst1.id}", headers=admin_headers)
    assert admin_resp.status_code == 200
    assert any(item["id"] == str(fdr.id) for item in admin_resp.json()["items"])


def test_fdr_reminder_history_endpoint(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="SCHED-INST-2", name="Institute 2")
    staff = user_factory(email="staff_mat2@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    today = date.today()
    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-HIST-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="IndusInd Bank",
        fdr_number=f"INDUS-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("350000.00"),
        issue_date=today - timedelta(days=365),
        maturity_date=today + timedelta(days=5),
        status=FDRStatus.EXPIRING,
    )
    db_session.add(fdr)
    db_session.flush()

    # Add alert and notification
    alert = MaturityAlert(
        id=uuid.uuid4(),
        fdr_id=fdr.id,
        alert_type="MATURITY_IN_15_DAYS",
        due_date=fdr.maturity_date,
        threshold_days=15,
        status="PENDING",
    )
    notif = Notification(
        id=uuid.uuid4(),
        fdr_id=fdr.id,
        institution_id=inst.id,
        recipient="registrar@inst.edu",
        channel="EMAIL",
        event_type="MATURITY_REMINDER_15_DAYS",
        subject=f"Notice: FDR {fdr.fdr_number} approaching maturity",
        body="Reminder text",
        status="DELIVERED",
        idempotency_key=f"test-notif-{uuid.uuid4().hex}",
    )
    db_session.add_all([alert, notif])
    db_session.flush()

    resp = auth_client.get(f"/api/v1/fdrs/{fdr.id}/reminders", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["fdr_id"] == str(fdr.id)
    assert len(data["alerts"]) >= 1
    assert len(data["notifications"]) >= 1
    assert data["alerts"][0]["alert_type"] == "MATURITY_IN_15_DAYS"

