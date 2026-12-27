from datetime import date
from decimal import Decimal
import hashlib
import io
from pathlib import Path
import uuid
import pytest

from app.core.security import create_access_token
from app.models.fdr import FDRDocument, FDRInstrument, FDRStatus
from app.models.user import UserRole
from app.services.document_integrity_service import document_integrity_service
from app.services.storage_service import storage_service


def test_compute_sha256_stream_and_bytes(tmp_path):
    """Verifies that streaming chunked hash matches memory hash and standard hashlib."""
    sample_data = b"%PDF-1.4 Mock PDF content for SHA256 integrity validation test " * 2000
    expected = hashlib.sha256(sample_data).hexdigest().lower()

    # In-memory bytes calculation
    bytes_result = document_integrity_service.compute_sha256_bytes(sample_data)
    assert bytes_result == expected

    # Stream file calculation
    test_file = tmp_path / "test_doc.pdf"
    test_file.write_bytes(sample_data)
    stream_result = document_integrity_service.compute_sha256_stream(test_file)
    assert stream_result == expected


def test_document_upload_and_integrity_verification(auth_client, user_factory, institution_factory, db_session):
    """Verifies full lifecycle: upload sets baseline SHA-256 and verify endpoint returns VERIFIED."""
    inst = institution_factory(code="INT-TEST-01", name="Integrity College 1")
    staff = user_factory(email="staff_int1@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-INT-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="HDFC Bank",
        fdr_number=f"HDFC-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("250000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # Upload PDF
    pdf_bytes = b"%PDF-1.4 Test PDF for Upload Verification\n%%EOF"
    expected_sha = hashlib.sha256(pdf_bytes).hexdigest().lower()

    response = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents?document_type=FDR_RECEIPT",
        headers=headers,
        files={"file": ("receipt.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert response.status_code == 201
    upload_data = response.json()
    doc_id = upload_data["id"]
    assert upload_data["checksum_sha256"] == expected_sha
    assert upload_data["hash_algorithm"] == "sha256"
    assert upload_data["integrity_status"] == "VERIFIED"

    # Verify integrity via direct endpoint
    v_resp = auth_client.post(
        f"/api/v1/documents/{doc_id}/verify-integrity",
        headers=headers,
    )
    assert v_resp.status_code == 200
    v_data = v_resp.json()
    assert v_data["status"] == "VERIFIED"
    assert v_data["is_valid"] is True
    assert v_data["expected_hash"] == expected_sha
    assert v_data["computed_hash"] == expected_sha
    assert v_data["hash_algorithm"] == "sha256"

    # Verify integrity via scoped endpoint
    v_scoped_resp = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/verify-integrity",
        headers=headers,
    )
    assert v_scoped_resp.status_code == 200
    assert v_scoped_resp.json()["status"] == "VERIFIED"


def test_tamper_detection_mismatch_preserves_baseline(auth_client, user_factory, institution_factory, db_session):
    """
    CRITICAL SECURITY TEST:
    Modifying the physical stored file on disk MUST trigger MISMATCH,
    log DOCUMENT_INTEGRITY_MISMATCH, and NEVER overwrite the baseline hash in DB.
    """
    inst = institution_factory(code="INT-TEST-02", name="Integrity College 2")
    staff = user_factory(email="staff_int2@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-INT-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number=f"SBI-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # Save original file
    original_bytes = b"%PDF-1.4 Original Pristine Deposit Certificate\n%%EOF"
    baseline_hash = hashlib.sha256(original_bytes).hexdigest().lower()

    rel_path, _, file_size, _ = storage_service.save_file(
        file_bytes=original_bytes,
        original_filename="pristine.pdf",
        content_type="application/pdf",
    )

    doc = FDRDocument(
        id=uuid.uuid4(),
        fdr_id=fdr.id,
        uploaded_by=staff.id,
        document_name="pristine.pdf",
        document_type="FDR_RECEIPT",
        storage_path=rel_path,
        mime_type="application/pdf",
        file_size_bytes=file_size,
        checksum_sha256=baseline_hash,
        hash_algorithm="sha256",
        integrity_status="VERIFIED",
        is_verified=True,
    )
    db_session.add(doc)
    db_session.flush()

    # Tamper with file on disk
    physical_file = (storage_service.base_dir / rel_path).resolve()
    assert physical_file.exists()
    tampered_bytes = b"%PDF-1.4 TAMPERED Depost Certificate Content Modified by Malicious Actor\n%%EOF"
    physical_file.write_bytes(tampered_bytes)
    tampered_hash = hashlib.sha256(tampered_bytes).hexdigest().lower()

    # Trigger integrity verification
    resp = auth_client.post(
        f"/api/v1/documents/{doc.id}/verify-integrity",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "MISMATCH"
    assert data["is_valid"] is False
    assert data["expected_hash"] == baseline_hash
    assert data["computed_hash"] == tampered_hash
    assert "MISMATCH" in data["remarks"].upper()

    # Verify that database baseline hash has NOT been overwritten!
    db_session.expire_all()
    fresh_doc = db_session.get(FDRDocument, doc.id)
    assert fresh_doc.checksum_sha256 == baseline_hash
    assert fresh_doc.integrity_status == "MISMATCH"
    assert fresh_doc.is_verified is False


def test_missing_file_returns_file_unavailable(auth_client, user_factory, institution_factory, db_session):
    """When the physical file is deleted or inaccessible, return FILE_UNAVAILABLE."""
    inst = institution_factory(code="INT-TEST-03", name="Integrity College 3")
    staff = user_factory(email="staff_int3@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-INT-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst.id,
        bank_name="Axis Bank",
        fdr_number=f"AXIS-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("100000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    doc = FDRDocument(
        id=uuid.uuid4(),
        fdr_id=fdr.id,
        uploaded_by=staff.id,
        document_name="missing.pdf",
        document_type="FDR_RECEIPT",
        storage_path="documents/non_existent_file_uuid.pdf",
        checksum_sha256="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        hash_algorithm="sha256",
        integrity_status="UNVERIFIED",
    )
    db_session.add(doc)
    db_session.flush()

    resp = auth_client.post(
        f"/api/v1/documents/{doc.id}/verify-integrity",
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "FILE_UNAVAILABLE"
    assert data["is_valid"] is False
    assert data["computed_hash"] is None


def test_document_integrity_multi_tenant_isolation(auth_client, user_factory, institution_factory, db_session):
    """Staff of Inst 2 must NOT be allowed to verify documents of Inst 1."""
    inst1 = institution_factory(code="INT-TEST-04", name="Integrity College 4")
    staff1 = user_factory(email="staff_int4@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst1.id)

    inst2 = institution_factory(code="INT-TEST-05", name="Integrity College 5")
    staff2 = user_factory(email="staff_int5@inst.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst2.id)
    token2 = create_access_token(subject=str(staff2.id), role=staff2.role, institution_id=inst2.id)
    headers2 = {"Authorization": f"Bearer {token2}"}

    fdr1 = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=f"FDR-INT-{uuid.uuid4().hex[:6].upper()}",
        institution_id=inst1.id,
        bank_name="Punjab National Bank",
        fdr_number=f"PNB-{uuid.uuid4().hex[:8]}",
        principal_amount=Decimal("300000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr1)
    db_session.flush()

    doc1 = FDRDocument(
        id=uuid.uuid4(),
        fdr_id=fdr1.id,
        uploaded_by=staff1.id,
        document_name="pnb.pdf",
        document_type="FDR_RECEIPT",
        checksum_sha256="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
    )
    db_session.add(doc1)
    db_session.flush()

    # User from inst2 attempts to verify doc1
    resp = auth_client.post(
        f"/api/v1/documents/{doc1.id}/verify-integrity",
        headers=headers2,
    )
    assert resp.status_code == 403
