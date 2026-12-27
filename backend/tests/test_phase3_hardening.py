from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import SessionLocal
from app.core.security import (
    clear_login_failures,
    create_access_token,
    get_password_hash,
    verify_password,
)
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument, FDRStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus
from app.services.audit_service import record_audit_event, verify_audit_chain
from app.services.report_service import sanitize_csv_cell
from app.services.storage_service import storage_service


def test_auditor_cannot_mutate_fdrs_or_workflows(auth_client, user_factory, institution_factory, db_session):
    """
    C-1 / RBAC Gate:
    Auditors must have strictly read-only access. Mutation endpoints (create, edit,
    submit, document upload, renewal, release request) must reject AUDITOR role with 403 Forbidden.
    """
    inst = institution_factory(code="AUDIT-TEST-INST")
    auditor = user_factory(email="auditor.check@aicte.gov.in", role=UserRole.AUDITOR)
    token = create_access_token(subject=str(auditor.id), role=auditor.role)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Auditor attempts to create FDR -> 403 Forbidden
    fdr_payload = {
        "reference_number": "REF-AUDIT-MUT-01",
        "institution_id": str(inst.id),
        "bank_name": "State Bank of India",
        "fdr_number": "SBI-AUDIT-001",
        "principal_amount": "500000.00",
        "currency": "INR",
        "issue_date": "2026-01-01",
        "maturity_date": "2031-01-01",
        "beneficiary_name": "Member Secretary, AICTE",
    }
    res_create = auth_client.post("/api/v1/fdrs", json=fdr_payload, headers=headers)
    assert res_create.status_code == 403
    assert "Operation not permitted" in res_create.json()["detail"]

    # Seed an FDR for testing update, submit, renew, release
    fdr = FDRInstrument(
        reference_number="REF-AUDIT-FDR-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-AUDIT-002",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # 2. Auditor attempts to update draft FDR -> 403 Forbidden
    res_update = auth_client.patch(
        f"/api/v1/fdrs/{fdr.id}",
        json={"branch_name": "Auditor Tamper Attempt"},
        headers=headers,
    )
    assert res_update.status_code == 403

    # 3. Auditor attempts to submit FDR -> 403 Forbidden
    res_submit = auth_client.post(f"/api/v1/fdrs/{fdr.id}/submit", headers=headers)
    assert res_submit.status_code == 403

    # 4. Auditor attempts to upload document -> 403 Forbidden
    res_upload = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files={"file": ("receipt.pdf", b"%PDF-1.4 sample content", "application/pdf")},
        headers=headers,
    )
    assert res_upload.status_code == 403

    # 5. Auditor attempts to request release -> 403 Forbidden
    res_release = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/release-requests",
        json={"reason": "Auditor attempting release"},
        headers=headers,
    )
    assert res_release.status_code == 403

    # 6. Auditor attempts to renew FDR -> 403 Forbidden
    res_renew = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/renew",
        json={"successor_fdr_id": str(fdr.id), "reason": "Auditor renewal attempt"},
        headers=headers,
    )
    assert res_renew.status_code == 403


def test_validate_fdr_cross_institution_blocked(auth_client, user_factory, institution_factory):
    """
    C-2 / Multi-Tenancy Scope:
    Institution staff from Institution A cannot call /fdrs/validate for Institution B.
    """
    inst_a = institution_factory(code="SCOPE-INST-A")
    inst_b = institution_factory(code="SCOPE-INST-B")

    staff_a = user_factory(email="staff.scope.a@inst-a.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_a.id)
    token_a = create_access_token(subject=str(staff_a.id), role=staff_a.role, institution_id=inst_a.id)
    headers = {"Authorization": f"Bearer {token_a}"}

    validate_payload = {
        "reference_number": "REF-VALIDATE-01",
        "bank_name": "State Bank of India",
        "amount": "500000.00",
        "issue_date": "2026-01-01",
        "maturity_date": "2031-01-01",
        "institution_id": str(inst_b.id),  # Targeting Institution B!
        "document_ids": [],
    }
    res = auth_client.post("/api/v1/fdrs/validate", json=validate_payload, headers=headers)
    assert res.status_code == 403
    assert "Cross-institution data access is strictly prohibited" in res.json()["detail"]


def test_document_magic_byte_and_extension_spoofing(auth_client, user_factory, institution_factory, db_session):
    """
    C-3 / Storage Security:
    Uploads claiming to be PDFs must strictly match %PDF- magic bytes.
    MIME spoofing (non-PDF bytes with application/pdf header) and extension spoofing
    must be rejected with HTTP 400.
    """
    inst = institution_factory(code="DOC-SEC-INST")
    staff = user_factory(email="staff.doc@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-DOC-SEC-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-DOC-001",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # 1. Spoofed Content: plain text pretending to be PDF
    res_spoof = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files={"file": ("fake.pdf", b"<html><script>alert(1)</script></html>", "application/pdf")},
        headers=headers,
    )
    assert res_spoof.status_code == 400
    assert "File content signature does not match" in res_spoof.json()["detail"]

    # 2. Spoofed Extension: PDF bytes but named with forbidden extension .exe
    res_bad_ext = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files={"file": ("malware.exe", b"%PDF-1.4 legitimate pdf content", "application/pdf")},
        headers=headers,
    )
    assert res_bad_ext.status_code == 400
    assert "Unsupported file extension" in res_bad_ext.json()["detail"]

    # 3. Authentic PDF upload succeeds
    res_ok = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files={"file": ("legit_receipt.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
        headers=headers,
    )
    assert res_ok.status_code == 201
    assert res_ok.json()["document_name"] == "legit_receipt.pdf"


def test_production_config_validation(monkeypatch):
    """
    M-1 / Production Startup Hardening:
    Settings must reject default dev SECRET_KEY, weak keys (<32 chars),
    or default dev database passwords in production mode.
    """
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # Default dev secret rejected in production
    with pytest.raises(ValueError, match="cannot use default development SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="aicte-fdr-portal-super-secret-dev-jwt-key-2026-sih",
            POSTGRES_PASSWORD="secure_prod_password_12345678",
        )

    # Short secret (< 32 chars) rejected in production
    with pytest.raises(ValueError, match="at least 32 characters long"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="short-secret-key-too-brief",
            POSTGRES_PASSWORD="secure_prod_password_12345678",
        )

    # Default dev DB password rejected in production
    with pytest.raises(ValueError, match="cannot use default development POSTGRES_PASSWORD"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 32,
            POSTGRES_PASSWORD="fdr_dev_password_only",
        )

    # Valid production settings pass
    prod_settings = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="prod-secret-key-that-is-at-least-32-chars-long",
        POSTGRES_PASSWORD="super_secure_production_password_2026",
    )
    assert prod_settings.ENVIRONMENT == "production"


def test_login_rate_limiting(client, user_factory):
    """
    M-3 / Authentication Hardening:
    Repeated failed login attempts trigger HTTP 429 Too Many Requests.
    """
    user = user_factory(email="rate.limit.target@aicte.gov.in", password="CorrectPassword123!")
    clear_login_failures(f"testclient:{user.email}")

    # 5 failed attempts
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "WrongPassword123!"},
        )
        assert res.status_code == 401

    # 6th attempt should be blocked with 429
    res_blocked = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "WrongPassword123!"},
    )
    assert res_blocked.status_code == 429
    assert "Too many failed login attempts" in res_blocked.json()["detail"]

    # Cleanup rate limit tracking
    clear_login_failures(f"testclient:{user.email}")


def test_password_empty_and_falsy_hashes():
    """
    Security Review:
    verify_password safely rejects empty, None, or invalid hashes without crashing or authenticating.
    get_password_hash enforces minimum length.
    """
    assert verify_password("", "") is False
    assert verify_password("ValidPassword123!", "") is False
    assert verify_password("", "$2b$12$QoO2VSbiu8p2RjQd3k/2Aelr/F8pfnMhyGg2QhQ2N.z0T8tVbIu2i") is False
    assert verify_password("ValidPassword123!", "plain_unhashed_string") is False
    assert verify_password("ValidPassword123!", None) is False

    with pytest.raises(Exception):
        get_password_hash("short")


def test_activation_blocked_by_open_critical_discrepancy(auth_client, user_factory, institution_factory, db_session):
    """
    C-4 / Financial Workflow:
    An FDR cannot be activated if an open CRITICAL discrepancy exists.
    Once resolved, activation succeeds.
    """
    inst = institution_factory(code="ACT-DISC-INST")
    officer = user_factory(email="officer.act@aicte.gov.in", role=UserRole.VERIFICATION_OFFICER)
    token = create_access_token(subject=str(officer.id), role=officer.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-ACT-DISC-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-ACT-001",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    # Add open critical discrepancy
    disc = Discrepancy(
        fdr_id=fdr.id,
        field_name="principal_amount",
        submitted_value="500000.00",
        extracted_value="400000.00",
        severity="CRITICAL",
        status=DiscrepancyStatus.OPEN,
    )
    db_session.add(disc)
    db_session.flush()

    # Attempt activation -> must be blocked (400)
    res_blocked = auth_client.post(f"/api/v1/fdrs/{fdr.id}/activate", headers=headers)
    assert res_blocked.status_code == 400
    assert "critical discrepancies remain open" in res_blocked.json()["detail"]

    # Resolve discrepancy
    res_resolve = auth_client.post(
        f"/api/v1/discrepancies/{disc.id}/resolve",
        json={"action": "RESOLVE", "resolution_note": "Verified with bank branch manager; submitted value confirmed."},
        headers=headers,
    )
    assert res_resolve.status_code == 200

    # Activation now succeeds
    res_act = auth_client.post(f"/api/v1/fdrs/{fdr.id}/activate", headers=headers)
    assert res_act.status_code == 200
    assert res_act.json()["status"] == "ACTIVE"


def test_discrepancy_re_resolution_blocked(auth_client, user_factory, institution_factory, db_session):
    """
    An already resolved or waived discrepancy cannot be resolved again.
    """
    inst = institution_factory(code="DISC-LOCK-INST")
    officer = user_factory(email="officer.disclock@aicte.gov.in", role=UserRole.VERIFICATION_OFFICER)
    token = create_access_token(subject=str(officer.id), role=officer.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-DISC-LOCK-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-DISC-002",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    disc = Discrepancy(
        fdr_id=fdr.id,
        field_name="fdr_number",
        submitted_value="SBI-DISC-002",
        extracted_value="SBI-DISC-999",
        severity="WARNING",
        status=DiscrepancyStatus.OPEN,
    )
    db_session.add(disc)
    db_session.flush()

    # First resolution: OK
    res1 = auth_client.post(
        f"/api/v1/discrepancies/{disc.id}/resolve",
        json={"action": "RESOLVE", "resolution_note": "Typographical error resolved."},
        headers=headers,
    )
    assert res1.status_code == 200

    # Second resolution attempt: Rejected (400)
    res2 = auth_client.post(
        f"/api/v1/discrepancies/{disc.id}/resolve",
        json={"action": "RESOLVE", "resolution_note": "Attempting second resolution."},
        headers=headers,
    )
    assert res2.status_code == 400
    assert "already in status 'RESOLVED'" in res2.json()["detail"]


def test_csv_formula_injection_and_negative_numbers():
    """
    M-5 / CSV Export Security:
    Values starting with =, +, -, @, \\t, \\r, | are prepended with ' to prevent CWE-1236.
    Legitimate numeric values (Decimal, int, float) including negative balances are preserved.
    """
    # Formula injection attempts
    assert sanitize_csv_cell("=cmd|' /C calc'!A0") == "'=cmd|' /C calc'!A0"
    assert sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_csv_cell("-cmd|' /C calc'!A0") == "'-cmd|' /C calc'!A0"
    assert sanitize_csv_cell("@SUM(1+1)") == "'@SUM(1+1)"
    assert sanitize_csv_cell("\tTAB_FORMULA") == "'\tTAB_FORMULA"
    assert sanitize_csv_cell("|PIPE_FORMULA") == "'|PIPE_FORMULA"

    # Legitimate numbers are preserved without quotes
    assert sanitize_csv_cell(Decimal("-150000.00")) == "-150000.00"
    assert sanitize_csv_cell(Decimal("500000.00")) == "500000.00"
    assert sanitize_csv_cell(-42) == "-42"
    assert sanitize_csv_cell(100) == "100"
    assert sanitize_csv_cell(-99.99) == "-99.99"
    assert sanitize_csv_cell(None) == ""


def test_concurrent_renewal_race_protection():
    """
    C-5 / Concurrency:
    Two competing transactions attempting to renew the same predecessor FDR.
    Row-level locking and unique constraint uq_renewal_prior_fdr ensure exactly one
    succeeds, and the second is safely rejected without corrupting lineage.
    """
    init_session = SessionLocal()
    from app.models.institution import Institution
    from app.models.user import User

    inst_id = uuid.uuid4()
    inst = Institution(
        id=inst_id,
        institution_code=f"RACE-{uuid.uuid4().hex[:6]}",
        institution_name="Concurrency Race College",
        is_active=True,
    )
    init_session.add(inst)

    staff_id = uuid.uuid4()
    staff = User(
        id=staff_id,
        email=f"staff.{uuid.uuid4().hex[:6]}@race.edu",
        hashed_password=get_password_hash("Password123!"),
        full_name="Race Staff",
        role=UserRole.INSTITUTION_STAFF.value,
        institution_id=inst_id,
        is_active=True,
    )
    init_session.add(staff)

    prior_id = uuid.uuid4()
    succ1_id = uuid.uuid4()
    succ2_id = uuid.uuid4()

    fdr_prior = FDRInstrument(
        id=prior_id,
        reference_number=f"REF-PRIOR-{uuid.uuid4().hex[:8]}",
        institution_id=inst_id,
        bank_name="State Bank of India",
        fdr_number=f"SBI-P-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2021, 1, 1),
        maturity_date=date(2026, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    fdr_succ_1 = FDRInstrument(
        id=succ1_id,
        reference_number=f"REF-S1-{uuid.uuid4().hex[:8]}",
        institution_id=inst_id,
        bank_name="State Bank of India",
        fdr_number=f"SBI-S1-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    fdr_succ_2 = FDRInstrument(
        id=succ2_id,
        reference_number=f"REF-S2-{uuid.uuid4().hex[:8]}",
        institution_id=inst_id,
        bank_name="State Bank of India",
        fdr_number=f"SBI-S2-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    init_session.add_all([fdr_prior, fdr_succ_1, fdr_succ_2])
    init_session.commit()
    init_session.close()

    def try_renewal(successor_id: uuid.UUID) -> str:
        from app.services.fdr_service import fdr_lifecycle_service
        session = SessionLocal()
        try:
            p = session.get(FDRInstrument, prior_id)
            s = session.get(FDRInstrument, successor_id)
            u = session.get(User, staff_id)
            fdr_lifecycle_service.process_renewal_replacement(
                db=session,
                prior_fdr=p,
                successor_fdr=s,
                reason="Concurrent renewal test",
                actor=u,
            )
            session.commit()
            return "SUCCESS"
        except Exception as e:
            session.rollback()
            return f"FAILED: {e}"
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            f1 = executor.submit(try_renewal, succ1_id)
            f2 = executor.submit(try_renewal, succ2_id)
            r1, r2 = f1.result(), f2.result()

        results = [r1, r2]
        # Exactly one must succeed, and one must fail
        success_count = sum(1 for r in results if r == "SUCCESS")
        failed_count = sum(1 for r in results if "FAILED" in r)
        assert success_count == 1, f"Expected 1 success, got {results}"
        assert failed_count == 1, f"Expected 1 failure, got {results}"
    finally:
        clean_session = SessionLocal()
        try:
            from app.models.workflow import RenewalLink
            clean_session.query(RenewalLink).filter(RenewalLink.prior_fdr_id == prior_id).delete()
            clean_session.query(FDRInstrument).filter(FDRInstrument.id.in_([prior_id, succ1_id, succ2_id])).delete()
            clean_session.query(User).filter(User.id == staff_id).delete()
            clean_session.query(Institution).filter(Institution.id == inst_id).delete()
            clean_session.commit()
        except Exception:
            clean_session.rollback()
        finally:
            clean_session.close()


def test_concurrent_audit_chain_no_forks():
    """
    H-1 / Concurrency:
    Multiple worker threads appending audit events concurrently against PostgreSQL.
    With pg_advisory_xact_lock serializing the chain head calculation,
    the resulting hash chain must verify completely INTACT with zero broken links or forks.
    """
    def log_event(worker_id: int):
        session = SessionLocal()
        try:
            for step in range(3):
                record_audit_event(
                    db=session,
                    action=f"CONCURRENT_WORKER_EVENT",
                    target_type="concurrency_test",
                    target_id=f"W{worker_id}-S{step}",
                    event_metadata={"worker": worker_id, "step": step},
                )
                session.commit()
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(log_event, i) for i in range(4)]
        for f in futures:
            f.result()

    # Now verify chain integrity across the entire database
    check_session = SessionLocal()
    try:
        verify_result = verify_audit_chain(check_session)
        assert verify_result["is_valid"] is True, f"Audit chain broke: {verify_result}"
        assert verify_result["chain_status"] == "INTACT"
        assert verify_result["total_events"] >= 12
    finally:
        check_session.close()
