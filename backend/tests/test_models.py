import uuid
from datetime import date, timedelta
from decimal import Decimal
import pytest
from sqlalchemy.exc import IntegrityError
from app.models import (
    AuditEvent,
    FDRDocument,
    FDRInstrument,
    FDRStatus,
    Institution,
    User,
)


def test_create_institution(db_session):
    """Verify creation of a valid Institution entity."""
    inst = Institution(
        institution_code="1-12345678",
        institution_name="National Institute of Technology",
        address="123 Academic Campus",
        state="Maharashtra",
        contact_email="director@nit.example.edu",
        contact_phone="+91-22-12345678",
        is_active=True,
    )
    db_session.add(inst)
    db_session.flush()

    assert inst.id is not None
    assert isinstance(inst.id, uuid.UUID)
    assert inst.institution_code == "1-12345678"
    assert inst.is_active is True
    assert inst.created_at is not None
    assert inst.updated_at is not None


def test_institution_code_unique_constraint(db_session):
    """Enforce uniqueness of institution_code."""
    inst1 = Institution(
        institution_code="AICTE-UNIQ-001",
        institution_name="College of Engineering Alpha",
    )
    db_session.add(inst1)
    db_session.flush()

    inst2 = Institution(
        institution_code="AICTE-UNIQ-001",
        institution_name="College of Engineering Beta",
    )
    db_session.add(inst2)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_create_user_with_institution(db_session):
    """Verify user associated with an institution."""
    inst = Institution(
        institution_code="AICTE-INST-USER",
        institution_name="Global Institute of Science",
    )
    db_session.add(inst)
    db_session.flush()

    user = User(
        institution_id=inst.id,
        email="principal@globalinst.edu",
        full_name="Dr. Jane Doe",
        role="INSTITUTION_USER",
    )
    db_session.add(user)
    db_session.flush()

    assert user.id is not None
    assert user.institution_id == inst.id
    assert user.institution.institution_name == "Global Institute of Science"


def test_create_user_without_institution(db_session):
    """Verify central AICTE Admin user without an associated institution."""
    admin_user = User(
        institution_id=None,
        email="admin@aicte-india.org",
        full_name="Central AICTE Officer",
        role="AICTE_ADMIN",
    )
    db_session.add(admin_user)
    db_session.flush()

    assert admin_user.id is not None
    assert admin_user.institution_id is None


def test_user_email_unique_constraint(db_session):
    """Enforce unique email constraint across all users."""
    u1 = User(email="duplicate@example.com", full_name="User One")
    db_session.add(u1)
    db_session.flush()

    u2 = User(email="duplicate@example.com", full_name="User Two")
    db_session.add(u2)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_create_fdr_instrument_lifecycle(db_session):
    """Verify FDR creation, exact monetary decimal, and lifecycle status."""
    inst = Institution(
        institution_code="INST-FDR-001",
        institution_name="Pioneer Engineering College",
    )
    db_session.add(inst)
    db_session.flush()

    import uuid as _uuid
    fdr = FDRInstrument(
        reference_number=f"FDR-TEST-{_uuid.uuid4().hex[:8].upper()}",
        institution_id=inst.id,
        bank_name="State Bank of India",
        branch_name="New Delhi Main Branch",
        branch_code="SBI0000691",
        ifsc_code="SBIN0000691",
        fdr_number=f"SBI-FDR-{_uuid.uuid4().hex[:10].upper()}",
        principal_amount=Decimal("500000.00"),
        currency="INR",
        issue_date=date(2026, 1, 15),
        maturity_date=date(2031, 1, 15),
        interest_rate=Decimal("7.25"),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    assert fdr.id is not None
    assert fdr.principal_amount == Decimal("500000.00")
    assert isinstance(fdr.principal_amount, Decimal)
    assert fdr.beneficiary_name == "Member Secretary, AICTE"
    assert fdr.status == FDRStatus.DRAFT

    # Transition through statuses
    for new_status in (
        FDRStatus.SUBMITTED,
        FDRStatus.ACTIVE,
        FDRStatus.EXPIRING,
        FDRStatus.MATURED,
        FDRStatus.RELEASED,
        FDRStatus.CLOSED,
    ):
        fdr.status = new_status
        db_session.flush()
        assert fdr.status == new_status


def test_fdr_duplicate_prevention_rule(db_session):
    """
    Test documented duplicate-prevention rule:
    1. Instruments from the SAME bank with the SAME fdr_number must FAIL.
    2. Instruments from DIFFERENT banks with the SAME fdr_number must SUCCEED.
    """
    inst = Institution(
        institution_code="INST-DUP-001",
        institution_name="Test Duplicate Prevention Institute",
    )
    db_session.add(inst)
    db_session.flush()

    today = date(2026, 3, 1)
    maturity = today + timedelta(days=365 * 5)

    # 1. First instrument: SBI with FDR number "REC-10001"
    fdr_sbi = FDRInstrument(
        reference_number="FDR-REF-SBI-1",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="REC-10001",
        principal_amount=Decimal("100000.00"),
        issue_date=today,
        maturity_date=maturity,
    )
    db_session.add(fdr_sbi)
    db_session.flush()

    # 2. Second instrument: DIFFERENT bank (Punjab National Bank) with SAME fdr_number "REC-10001"
    # This MUST SUCCEED without treating unrelated banks as duplicates.
    fdr_pnb = FDRInstrument(
        reference_number="FDR-REF-PNB-1",
        institution_id=inst.id,
        bank_name="Punjab National Bank",
        fdr_number="REC-10001",
        principal_amount=Decimal("200000.00"),
        issue_date=today,
        maturity_date=maturity,
    )
    db_session.add(fdr_pnb)
    db_session.flush()

    assert fdr_sbi.id is not None
    assert fdr_pnb.id is not None

    # 3. Third instrument: SAME bank (State Bank of India) with DUPLICATE fdr_number "REC-10001"
    # This MUST FAIL due to composite uniqueness constraint uq_fdr_bank_instrument_number.
    fdr_sbi_dup = FDRInstrument(
        reference_number="FDR-REF-SBI-DUP",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="REC-10001",
        principal_amount=Decimal("300000.00"),
        issue_date=today,
        maturity_date=maturity,
    )
    db_session.add(fdr_sbi_dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_fdr_positive_principal_constraint(db_session):
    """Enforce ck_fdr_positive_principal (principal_amount > 0)."""
    inst = Institution(
        institution_code="INST-CHK-001",
        institution_name="Check Constraint Institute",
    )
    db_session.add(inst)
    db_session.flush()

    today = date(2026, 3, 1)
    fdr = FDRInstrument(
        reference_number="FDR-ZERO-AMOUNT",
        institution_id=inst.id,
        bank_name="Canara Bank",
        fdr_number="CAN-0001",
        principal_amount=Decimal("0.00"),  # Violates principal_amount > 0
        issue_date=today,
        maturity_date=today + timedelta(days=365),
    )
    db_session.add(fdr)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_fdr_maturity_after_issue_constraint(db_session):
    """Enforce ck_fdr_maturity_after_issue (maturity_date >= issue_date)."""
    inst = Institution(
        institution_code="INST-CHK-002",
        institution_name="Date Check Institute",
    )
    db_session.add(inst)
    db_session.flush()

    today = date(2026, 6, 1)
    yesterday = today - timedelta(days=1)

    fdr = FDRInstrument(
        reference_number="FDR-INVALID-DATES",
        institution_id=inst.id,
        bank_name="Bank of Baroda",
        fdr_number="BOB-0001",
        principal_amount=Decimal("150000.00"),
        issue_date=today,
        maturity_date=yesterday,  # Violates maturity_date >= issue_date
    )
    db_session.add(fdr)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_fdr_document_metadata_and_cascade(db_session):
    """Verify document metadata relationship and cascade deletion."""
    inst = Institution(
        institution_code="INST-DOC-001",
        institution_name="Document Institute",
    )
    db_session.add(inst)
    db_session.flush()

    today = date(2026, 5, 1)
    fdr = FDRInstrument(
        reference_number="FDR-DOC-REF-01",
        institution_id=inst.id,
        bank_name="HDFC Bank",
        fdr_number="HDFC-9999",
        principal_amount=Decimal("250000.00"),
        issue_date=today,
        maturity_date=today + timedelta(days=365 * 3),
    )
    db_session.add(fdr)
    db_session.flush()

    doc = FDRDocument(
        fdr_id=fdr.id,
        document_name="scanned_fdr_certificate.pdf",
        document_type="FDR_RECEIPT",
        storage_path="documents/2026/05/scanned_fdr_certificate.pdf",
        mime_type="application/pdf",
        file_size_bytes=1048576,
        checksum_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        is_verified=False,
    )
    db_session.add(doc)
    db_session.flush()

    assert doc.id is not None
    assert doc.fdr.id == fdr.id
    assert len(fdr.documents) == 1

    # Cascade delete verification
    doc_id = doc.id
    db_session.delete(fdr)
    db_session.flush()

    deleted_doc = db_session.get(FDRDocument, doc_id)
    assert deleted_doc is None


def test_audit_event_logging(db_session):
    """Verify AuditEvent recording and JSON metadata retention."""
    audit = AuditEvent(
        actor_id=uuid.uuid4(),
        actor_email="audit.officer@aicte-india.org",
        action="FDR_SUBMITTED",
        target_type="fdr_instrument",
        target_id="FDR-2026-000001",
        client_ip="192.168.1.100",
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        event_metadata={"submission_channel": "PORTAL", "batch_id": 42},
        previous_state={"status": "DRAFT"},
        new_state={"status": "SUBMITTED"},
    )
    db_session.add(audit)
    db_session.flush()

    assert audit.id is not None
    assert audit.action == "FDR_SUBMITTED"
    assert audit.event_metadata["submission_channel"] == "PORTAL"
    assert audit.previous_state["status"] == "DRAFT"
    assert audit.new_state["status"] == "SUBMITTED"
    assert audit.created_at is not None
