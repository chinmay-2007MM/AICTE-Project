from decimal import Decimal
import io
import pytest
from app.core.security import create_access_token
from app.models.fdr import DocumentReviewStatus, FDRInstrument, FDRStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy


def test_document_upload_and_ocr_extraction(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="DOC-INST-01")
    user = user_factory(email="staff@doc.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-DOC-TEST-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-DOC-9900",
        principal_amount=Decimal("500000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # Create synthetic PDF content with a DELIBERATE amount mismatch
    # Submitted: 5,00,000.00 | Document text contains: Principal Amount: Rs. 100,000.00
    pdf_content = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Length 120 >> stream\n"
        b"(Fixed Deposit Receipt: SBI-DOC-9900) Tj\n"
        b"(Bank: State Bank of India) Tj\n"
        b"(Principal Amount: Rs. 100,000.00) Tj\n"
        b"endstream\nendobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
    )

    files = {
        "file": ("fdr_receipt.pdf", io.BytesIO(pdf_content), "application/pdf")
    }
    data = {"document_type": "FDR_RECEIPT"}

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files=files,
        data=data,
        headers=headers,
    )
    assert res.status_code == 201
    doc_data = res.json()
    assert doc_data["document_name"] == "fdr_receipt.pdf"
    assert doc_data["checksum_sha256"] is not None
    assert len(doc_data["checksum_sha256"]) == 64
    assert doc_data["file_size_bytes"] == len(pdf_content)

    # Verify that OCR discrepancy detection flagged the amount mismatch automatically
    db_session.refresh(fdr)
    assert fdr.review_status == DocumentReviewStatus.NEEDS_CORRECTION
    assert doc_data["review_status"] == "NEEDS_CORRECTION"

    # Check that Discrepancy record was saved in DB
    discs = list(fdr.discrepancies)
    assert len(discs) >= 1
    amt_disc = next(d for d in discs if d.field_name == "principal_amount")
    assert amt_disc.submitted_value == "500000.00"
    assert amt_disc.extracted_value == "100000.00"
    assert amt_disc.severity == "CRITICAL"
    assert amt_disc.status.value == "OPEN"


def test_document_upload_unsupported_format(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="UNSUP-INST-01")
    user = user_factory(email="staff@unsup.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-UNSUP-01",
        institution_id=inst.id,
        bank_name="Canara Bank",
        fdr_number="CAN-0099",
        principal_amount=Decimal("200000.00"),
        issue_date="2026-01-01",
        maturity_date="2029-01-01",
    )
    db_session.add(fdr)
    db_session.flush()

    files = {
        "file": ("malicious_script.exe", io.BytesIO(b"MZ\x90\x00\x03"), "application/x-msdownload")
    }
    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/documents",
        files=files,
        headers=headers,
    )
    assert res.status_code == 400
    assert "Unsupported file extension" in res.json()["detail"]


def test_cross_institution_document_download_blocked(auth_client, user_factory, institution_factory, db_session):
    inst_a = institution_factory(code="INST-DOWN-A")
    inst_b = institution_factory(code="INST-DOWN-B")

    user_a = user_factory(email="user.a@inst-a.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_a.id)
    user_b = user_factory(email="user.b@inst-b.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_b.id)

    token_a = create_access_token(subject=str(user_a.id), role=user_a.role, institution_id=inst_a.id)
    token_b = create_access_token(subject=str(user_b.id), role=user_b.role, institution_id=inst_b.id)

    fdr_a = FDRInstrument(
        reference_number="REF-DOWN-01",
        institution_id=inst_a.id,
        bank_name="HDFC Bank",
        fdr_number="HDFC-8899",
        principal_amount=Decimal("350000.00"),
        issue_date="2026-01-01",
        maturity_date="2029-01-01",
    )
    db_session.add(fdr_a)
    db_session.flush()

    # User A uploads a document
    pdf_bytes = b"%PDF-1.4 sample content"
    files = {"file": ("certificate.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res_up = auth_client.post(
        f"/api/v1/fdrs/{fdr_a.id}/documents",
        files=files,
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_up.status_code == 201
    doc_id = res_up.json()["id"]

    # User B attempts to download User A's document -> 403 Forbidden
    res_down = auth_client.get(
        f"/api/v1/fdrs/{fdr_a.id}/documents/{doc_id}/download",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res_down.status_code == 403
    assert "Cross-institution data access is strictly prohibited" in res_down.json()["detail"]
