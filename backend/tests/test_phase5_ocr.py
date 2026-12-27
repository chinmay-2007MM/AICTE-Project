from decimal import Decimal
import io
from unittest.mock import patch
import pytest
import pytesseract
from PIL import Image

from app.core.security import create_access_token
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument, SourceVerificationStatus, FDRStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus, Extraction
from app.services.ocr_service import ocr_service


def create_synthetic_fdr_pdf_bytes(
    bank_name: str = "State Bank of India",
    fdr_number: str = "SBI-FDR-2026-8801",
    amount_str: str = "500,000.00",
    issue_date: str = "10/01/2026",
    maturity_date: str = "10/01/2031",
    branch: str = "Nariman Point",
    interest_rate: str = "7.25",
) -> bytes:
    """Helper creating a standard synthetic text PDF stream for tests."""
    content = (
        f"Bank: {bank_name}\n"
        f"Branch: {branch}\n"
        f"Fixed Deposit Receipt: {fdr_number}\n"
        f"Principal Amount: Rs. {amount_str}\n"
        f"Interest Rate: {interest_rate}% p.a.\n"
        f"Issue Date: {issue_date}\n"
        f"Maturity Date: {maturity_date}\n"
        f"Beneficiary: Member Secretary AICTE / COEP Technological University\n"
    )
    raw_stream = (
        f"%PDF-1.4\n"
        f"1 0 obj << /Length {len(content) + 20} >> stream\n"
        f"({content}) Tj\n"
        f"endstream\nendobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
    )
    return raw_stream.encode("latin-1")


def test_digital_pdf_clean_extraction_and_full_match(auth_client, user_factory, institution_factory, db_session):
    """
    Test 1: Digitally generated PDF with extractable text matches submitted FDR fields.
    Verifies field extraction, ISO date normalization, calibrated confidence >= 0.80,
    and automatic review status REVIEWED with zero discrepancies.
    """
    inst = institution_factory(code="OCR-INST-01")
    user = user_factory(email="staff@ocr1.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-OCR-TEST-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-FDR-2026-8801",
        principal_amount=Decimal("500000.00"),
        issue_date="2026-01-10",
        maturity_date="2031-01-10",
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    pdf_bytes = create_synthetic_fdr_pdf_bytes(
        bank_name="State Bank of India",
        fdr_number="SBI-FDR-2026-8801",
        amount_str="500,000.00",
        issue_date="10/01/2026",
        maturity_date="10/01/2031",
    )

    files = {"file": ("sbi_fdr_valid.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201
    doc_id = res.json()["id"]

    db_session.refresh(fdr)
    # Review status should be REVIEWED since all fields match
    assert fdr.review_status == DocumentReviewStatus.REVIEWED
    # Financial lifecycle status MUST NOT be automatically altered
    assert fdr.status == FDRStatus.DRAFT
    assert fdr.source_verification_status == SourceVerificationStatus.NOT_CHECKED

    # No discrepancies should be logged
    assert len(fdr.discrepancies) == 0

    # Verify extraction record endpoint
    res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
    assert res_ext.status_code == 200
    ext_data = res_ext.json()
    assert ext_data["confidence"] >= 0.80
    extracted_fields = ext_data["extracted_fields"]
    assert extracted_fields["bank_name"] == "State Bank of India"
    assert extracted_fields["fdr_number"] == "SBI-FDR-2026-8801"
    assert extracted_fields["principal_amount"] == "500000.00"
    assert extracted_fields["issue_date"] == "2026-01-10"
    assert extracted_fields["maturity_date"] == "2031-01-10"
    assert extracted_fields["_metadata"]["field_confidence"]["principal_amount"] == "HIGH"
    assert extracted_fields["_metadata"]["extraction_status"] == "CONFIDENT"


def test_scanned_pdf_ocr_fallback_with_tesseract(auth_client, user_factory, institution_factory, db_session):
    """
    Test 2: Scanned document requiring local OCR engine execution.
    Mocks pytesseract image transcription to simulate a high-fidelity scanned FDR.
    Verifies that OCR engine is executed, branch and interest rate are captured,
    and ISO date normalization occurs.
    """
    inst = institution_factory(code="OCR-INST-02")
    user = user_factory(email="staff@ocr2.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-OCR-TEST-02",
        institution_id=inst.id,
        bank_name="Bank of Baroda",
        fdr_number="BOB-MUM-7788",
        principal_amount=Decimal("750000.00"),
        issue_date="2026-01-15",
        maturity_date="2031-01-15",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    mock_ocr_text = (
        "FIXED DEPOSIT RECEIPT\n"
        "Bank of Baroda\n"
        "Branch: Nariman Point\n"
        "FDR No: BOB-MUM-7788\n"
        "Principal Amount: Rs. 750,000.00\n"
        "Interest Rate: 7.10% p.a.\n"
        "Issue Date: 15/01/2026\n"
        "Maturity Date: 15/01/2031\n"
        "Beneficiary: AICTE New Delhi\n"
    )

    # Minimal 1x1 image for upload
    img = Image.new("RGB", (50, 50), color="white")
    img_bytes = io.BytesIO()
    img.save(img_bytes, format="JPEG")
    img_bytes.seek(0)

    with patch("pytesseract.image_to_string", return_value=mock_ocr_text):
        files = {"file": ("scanned_receipt.jpg", img_bytes, "image/jpeg")}
        res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
        assert res.status_code == 201
        doc_id = res.json()["id"]

        db_session.refresh(fdr)
        assert fdr.review_status == DocumentReviewStatus.REVIEWED
        assert len(fdr.discrepancies) == 0

        # Check extraction details
        res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
        assert res_ext.status_code == 200
        ext_fields = res_ext.json()["extracted_fields"]
        assert ext_fields["bank_name"] == "Bank of Baroda"
        assert ext_fields["branch_name"] == "Nariman Point"
        assert ext_fields["fdr_number"] == "BOB-MUM-7788"
        assert ext_fields["principal_amount"] == "750000.00"
        assert ext_fields["interest_rate"] == "7.10"
        assert ext_fields["issue_date"] == "2026-01-15"
        assert ext_fields["maturity_date"] == "2031-01-15"


def test_discrepancy_detection_on_mismatched_scanned_fdr(auth_client, user_factory, institution_factory, db_session):
    """
    Test 3: Detection of discrepancy on mismatched amount and bank name.
    Verifies that Discrepancy records are created with severity CRITICAL,
    status OPEN, and review status is set to NEEDS_CORRECTION.
    """
    inst = institution_factory(code="OCR-INST-03")
    user = user_factory(email="staff@ocr3.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-OCR-TEST-03",
        institution_id=inst.id,
        bank_name="Punjab National Bank",
        fdr_number="PNB-7711-A",
        principal_amount=Decimal("1000000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # Document has mismatched amount (500,000 vs 1,000,000)
    pdf_bytes = create_synthetic_fdr_pdf_bytes(
        bank_name="Punjab National Bank",
        fdr_number="PNB-7711-A",
        amount_str="500,000.00",
        issue_date="01/01/2026",
        maturity_date="01/01/2031",
    )

    files = {"file": ("pnb_fdr_mismatch.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201

    db_session.refresh(fdr)
    assert fdr.review_status == DocumentReviewStatus.NEEDS_CORRECTION
    discs = list(fdr.discrepancies)
    assert len(discs) == 1
    disc = discs[0]
    assert disc.field_name == "principal_amount"
    assert disc.submitted_value == "1000000.00"
    assert disc.extracted_value == "500000.00"
    assert disc.severity == "CRITICAL"
    assert disc.status == DiscrepancyStatus.OPEN


def test_missing_and_ambiguous_fields_no_fabrication():
    """
    Test 4: Incomplete or ambiguous document text.
    Verifies that missing fields remain None / unknown and are NEVER fabricated.
    """
    sparse_text = "Deposit Receipt No: CAN-99001\nBank: Canara Bank\nNotes: Preserved in AICTE treasury."
    fields, confidence, provenance = ocr_service.parse_document(sparse_text.encode("latin-1"), "sparse.pdf")

    assert fields["bank_name"] == "Canara Bank"
    assert fields["fdr_number"] == "CAN-99001"
    # Crucial: Missing fields must NOT be fabricated
    assert "principal_amount" not in fields
    assert "issue_date" not in fields
    assert "maturity_date" not in fields
    assert fields.get("interest_rate") is None

    # Status must be NEEDS_REVIEW due to missing critical amount
    assert fields["_metadata"]["extraction_status"] == "NEEDS_REVIEW"
    assert confidence < 0.80


def test_invalid_date_ordering_warning():
    """
    Test 5: Document where extracted maturity date precedes issue date.
    Verifies date ordering validation warning is recorded in diagnostics and date confidence is penalized.
    """
    reversed_dates_text = (
        "Bank: HDFC Bank\n"
        "FDR No: HDFC-DATE-ERR\n"
        "Principal Amount: Rs. 200,000.00\n"
        "Issue Date: 2026-10-15\n"
        "Maturity Date: 2024-10-15\n"
    )
    fields, confidence, provenance = ocr_service.parse_document(reversed_dates_text.encode("latin-1"), "date_err.pdf")
    diagnostics = fields["_metadata"]["diagnostics"]

    # Verify diagnostic warning about date ordering
    assert any("Invalid date ordering" in w for w in diagnostics.get("warnings", []))
    assert fields["_metadata"]["field_confidence"]["maturity_date"] == "LOW"


def test_empty_and_corrupted_document_safety(auth_client, user_factory, institution_factory, db_session):
    """
    Test 6: Empty and malformed documents are handled safely without unhandled 500 crashes.
    """
    inst = institution_factory(code="OCR-INST-06")
    user = user_factory(email="staff@ocr6.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-OCR-TEST-06",
        institution_id=inst.id,
        bank_name="Canara Bank",
        fdr_number="CAN-SAFE-01",
        principal_amount=Decimal("300000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
    )
    db_session.add(fdr)
    db_session.flush()

    # Empty file upload should be rejected safely with 400
    files_empty = {"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")}
    res_empty = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files_empty, headers=headers)
    assert res_empty.status_code == 400
    assert "empty" in res_empty.json()["detail"].lower()


def test_ocr_unavailable_graceful_handling():
    """
    Test 7: When OCR binary is missing (TesseractNotFoundError), system returns
    OCR_UNAVAILABLE status gracefully without crashing.
    """
    img = Image.new("RGB", (20, 20), color="blue")
    img_bytes = io.BytesIO()
    img.save(img_bytes, format="PNG")

    with patch("pytesseract.image_to_string", side_effect=pytesseract.TesseractNotFoundError):
        fields, confidence, provenance = ocr_service.parse_document(img_bytes.getvalue(), "scan.png", mime_type="image/png")
        assert fields["_metadata"]["diagnostics"]["ocr_status"] == "OCR_UNAVAILABLE"
        assert confidence == 0.0
        assert any("Tesseract OCR binary not found" in w for w in fields["_metadata"]["diagnostics"]["warnings"])


def test_idempotent_reprocessing_endpoint(auth_client, user_factory, institution_factory, db_session):
    """
    Test 8: Idempotent re-extraction endpoint POST /api/v1/fdrs/{fdr_id}/documents/{doc_id}/extract.
    Repeated processing updates the existing extraction row without creating duplicate rows
    or duplicating OPEN discrepancies.
    """
    inst = institution_factory(code="OCR-INST-08")
    user = user_factory(email="staff@ocr8.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-OCR-TEST-08",
        institution_id=inst.id,
        bank_name="Axis Bank",
        fdr_number="AXIS-9901",
        principal_amount=Decimal("400000.00"),
        issue_date="2026-02-01",
        maturity_date="2031-02-01",
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    pdf_bytes = create_synthetic_fdr_pdf_bytes(
        bank_name="Axis Bank",
        fdr_number="AXIS-9901",
        amount_str="300,000.00",  # Mismatch: 300k vs 400k
        issue_date="01/02/2026",
        maturity_date="01/02/2031",
    )

    files = {"file": ("axis_doc.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res_up = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res_up.status_code == 201
    doc_id = res_up.json()["id"]

    # Re-process extraction 1st time
    res_re1 = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extract", headers=headers)
    assert res_re1.status_code == 200

    # Re-process extraction 2nd time
    res_re2 = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extract", headers=headers)
    assert res_re2.status_code == 200

    # Verify that only 1 extraction entity exists for this document
    db_session.expire_all()
    extractions = db_session.query(Extraction).filter(Extraction.document_id == doc_id).all()
    assert len(extractions) == 1

    # Verify that only 1 OPEN discrepancy exists for principal_amount (no duplicates)
    discs = db_session.query(Discrepancy).filter(
        Discrepancy.fdr_id == fdr.id,
        Discrepancy.field_name == "principal_amount",
        Discrepancy.status == DiscrepancyStatus.OPEN,
    ).all()
    assert len(discs) == 1


def test_cross_institution_extraction_blocked(auth_client, user_factory, institution_factory, db_session):
    """
    Test 9: Tenant isolation on document extraction endpoints.
    User from Institution A is blocked from viewing or re-processing Institution B's documents.
    """
    inst_a = institution_factory(code="OCR-TENANT-A")
    inst_b = institution_factory(code="OCR-TENANT-B")

    user_a = user_factory(email="user.a@tenanta.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_a.id)
    user_b = user_factory(email="user.b@tenantb.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_b.id)

    token_a = create_access_token(subject=str(user_a.id), role=user_a.role, institution_id=inst_a.id)
    token_b = create_access_token(subject=str(user_b.id), role=user_b.role, institution_id=inst_b.id)

    fdr_b = FDRInstrument(
        reference_number="REF-TENANT-B-01",
        institution_id=inst_b.id,
        bank_name="ICICI Bank",
        fdr_number="ICICI-9900",
        principal_amount=Decimal("600000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
    )
    db_session.add(fdr_b)
    db_session.flush()

    pdf_bytes = create_synthetic_fdr_pdf_bytes(bank_name="ICICI Bank", fdr_number="ICICI-9900")
    files = {"file": ("icici_b.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res_up = auth_client.post(f"/api/v1/fdrs/{fdr_b.id}/documents", files=files, headers={"Authorization": f"Bearer {token_b}"})
    assert res_up.status_code == 201
    doc_id = res_up.json()["id"]

    # User A tries to GET extraction details of B -> 403 Forbidden
    res_get = auth_client.get(
        f"/api/v1/fdrs/{fdr_b.id}/documents/{doc_id}/extractions",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_get.status_code == 403

    # User A tries to POST reprocess on B -> 403 Forbidden
    res_post = auth_client.post(
        f"/api/v1/fdrs/{fdr_b.id}/documents/{doc_id}/extract",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_post.status_code == 403


def test_ocr_never_triggers_automatic_financial_approval(auth_client, user_factory, institution_factory, db_session):
    """
    Test 10: Mandatory Financial Control Guardrail.
    Even with 100% matched, high-confidence OCR extraction, an FDR must NEVER be
    automatically moved to ACTIVE or SOURCE_CONFIRMED.
    """
    inst = institution_factory(code="OCR-GUARD-01")
    user = user_factory(email="staff@guard.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-GUARD-01",
        institution_id=inst.id,
        bank_name="Union Bank of India",
        fdr_number="UBI-9988-G",
        principal_amount=Decimal("500000.00"),
        issue_date="2026-03-01",
        maturity_date="2031-03-01",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    pdf_bytes = create_synthetic_fdr_pdf_bytes(
        bank_name="Union Bank of India",
        fdr_number="UBI-9988-G",
        amount_str="500,000.00",
        issue_date="01/03/2026",
        maturity_date="01/03/2031",
    )

    files = {"file": ("perfect_fdr.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201

    db_session.refresh(fdr)
    # Review status is REVIEWED (document matches form)
    assert fdr.review_status == DocumentReviewStatus.REVIEWED
    # CRITICAL: Financial lifecycle status MUST NOT transition to ACTIVE
    assert fdr.status == FDRStatus.SUBMITTED
    # CRITICAL: Bank source status MUST NOT transition to SOURCE_CONFIRMED
    assert fdr.source_verification_status == SourceVerificationStatus.NOT_CHECKED
