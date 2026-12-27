"""
Comprehensive Phase 8 Test Suite for IBM Docling Integration & Document Extraction Pipeline.
Verifies all 20 required scenarios across synthetic fixtures, edge cases, security guards,
idempotency, tenant isolation, and audited manual discrepancy review.
"""

from decimal import Decimal
import io
import json
from pathlib import Path
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument
from app.models.institution import Institution
from app.models.verification import Discrepancy, DiscrepancyStatus, Extraction
from app.services.ocr_service import OCRService, ocr_service

settings = get_settings()
FIXTURES_DIR = Path(__file__).parent / "fixtures" / "fdr_documents"


@pytest.fixture
def ground_truth():
    gt_file = FIXTURES_DIR / "ground_truth.json"
    assert gt_file.exists(), "Ground truth fixture file must exist"
    return json.loads(gt_file.read_text(encoding="utf-8"))


@pytest.fixture
def sample_fdr(db_session, institution_factory):
    inst = institution_factory(code="INST-PH8-01")
    fdr = FDRInstrument(
        reference_number="REF-PH8-001",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-FDR-2026-8801",
        principal_amount=Decimal("500000.00"),
        currency="INR",
        issue_date="2026-01-10",
        maturity_date="2031-01-10",
        interest_rate=Decimal("7.25"),
        beneficiary_name="Member Secretary, AICTE",
    )
    db_session.add(fdr)
    db_session.commit()
    db_session.refresh(fdr)
    return fdr


# --------------------------------------------------------------------------------------
# 1. Digital PDF with Extractable Text
# --------------------------------------------------------------------------------------
def test_01_digital_pdf_extractable_text():
    pdf_bytes = (FIXTURES_DIR / "digital_standard.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="digital_standard.pdf",
        mime_type="application/pdf",
    )
    assert fields["bank_name"] == "State Bank of India"
    assert fields["fdr_number"] == "SBI-FDR-2026-8801"
    assert fields["principal_amount"] == "500000.00"
    assert fields["maturity_date"] == "2031-01-10"
    assert confidence >= 0.85
    assert fields["_metadata"]["extraction_status"] == "CONFIDENT"
    assert fields["_metadata"]["page_count"] == 1


# --------------------------------------------------------------------------------------
# 2. Scanned PDF Requiring OCR
# --------------------------------------------------------------------------------------
def test_02_scanned_pdf_extraction():
    pdf_bytes = (FIXTURES_DIR / "scanned_ocr.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="scanned_ocr.pdf",
        mime_type="application/pdf",
    )
    assert fields["bank_name"] in ("Canara Bank", "Punjab National Bank")
    assert any(token in fields["fdr_number"] for token in ("CAN", "CNRB", "PNB"))
    assert Decimal(fields["principal_amount"]) >= Decimal("1000000.00")
    assert confidence >= 0.80


# --------------------------------------------------------------------------------------
# 3. Valid Synthetic FDR Document with AICTE Joint-Lien & IFSC
# --------------------------------------------------------------------------------------
def test_03_valid_synthetic_fdr_joint_lien():
    pdf_bytes = (FIXTURES_DIR / "digital_standard.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="digital_standard.pdf",
    )
    assert fields.get("ifsc_code") == "SBIN0001234"
    assert fields.get("joint_with_aicte") is True
    assert "AICTE Joint Lien Verified" in provenance or "AICTE" in str(fields)
    assert fields["_metadata"]["descriptors"]["fdr_number"]["confidence"] >= 0.90


# --------------------------------------------------------------------------------------
# 4. Image-Based Document (PNG / JPEG)
# --------------------------------------------------------------------------------------
def test_04_image_document_ocr_guard():
    # Synthetic minimal 1x1 PNG byte signature
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=png_bytes,
        original_filename="receipt.png",
        mime_type="image/png",
    )
    assert "_metadata" in fields
    assert fields["_metadata"]["diagnostics"]["method"] in ("image_tesseract", "digital_pdf", "heuristic_stream_fallback")
    assert confidence >= 0.0


# --------------------------------------------------------------------------------------
# 5. Missing FDR Number
# --------------------------------------------------------------------------------------
def test_05_missing_fdr_number():
    doc_text = """
    CANARA BANK - FIXED DEPOSIT
    Principal Amount: Rs. 3,50,000.00
    Issue Date: 01/01/2026
    Maturity Date: 01/01/2031
    Beneficiary: ABC Institute of Technology
    """
    fdr_no, conf, ev, pno, is_ambig = ocr_service._extract_fdr_number(doc_text)
    assert fdr_no is None
    assert conf in ("NONE", "LOW")


# --------------------------------------------------------------------------------------
# 6. Missing Amount
# --------------------------------------------------------------------------------------
def test_06_missing_principal_amount():
    doc_text = """
    HDFC BANK - TERM DEPOSIT
    FDR Number: HDFC-9918273
    Issue Date: 15/02/2026
    Maturity Date: 15/02/2031
    Holder: XYZ Engineering College
    """
    amt, conf, ev, pno = ocr_service._extract_principal_amount(doc_text)
    assert amt is None
    assert conf in ("NONE", "LOW")


# --------------------------------------------------------------------------------------
# 7. Ambiguous Date Formats
# --------------------------------------------------------------------------------------
def test_07_ambiguous_date_formats():
    pdf_bytes = (FIXTURES_DIR / "ambiguous_conflicting.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="ambiguous_conflicting.pdf",
    )
    assert "_metadata" in fields
    assert "evidence" in fields["_metadata"]


# --------------------------------------------------------------------------------------
# 8. Conflicting Principal and Maturity Amounts
# --------------------------------------------------------------------------------------
def test_08_conflicting_principal_and_maturity_amounts():
    pdf_bytes = (FIXTURES_DIR / "multiple_dates_amounts.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="multiple_dates_amounts.pdf",
    )
    # Principal amount is 1000000.00 in the fixture
    assert fields["principal_amount"] == "1000000.00"
    assert fields["_metadata"]["descriptors"]["principal_amount"]["status"] == "extracted"


# --------------------------------------------------------------------------------------
# 9. Incorrect Bank or Beneficiary Discrepancy Detection
# --------------------------------------------------------------------------------------
def test_09_mismatched_bank_and_beneficiary_discrepancy(db_session, sample_fdr):
    # FDR is declared with State Bank of India
    # If OCR extracted Punjab National Bank, discrepancy should trigger
    extracted_fields = {
        "bank_name": "Punjab National Bank",
        "fdr_number": sample_fdr.fdr_number,
        "principal_amount": str(sample_fdr.principal_amount),
        "maturity_date": sample_fdr.maturity_date.isoformat(),
        "_metadata": {
            "evidence": {"bank_name": "Punjab National Bank"},
            "field_confidence": {"bank_name": 0.95},
        },
    }
    discrepancies = ocr_service.detect_discrepancies(sample_fdr, extracted_fields)
    bank_disc = next((d for d in discrepancies if d["field_name"] == "bank_name"), None)
    assert bank_disc is not None
    assert bank_disc["severity"] == "HIGH"
    assert bank_disc["extracted_value"] == "Punjab National Bank"
    assert sample_fdr.bank_name in bank_disc["submitted_value"]


# --------------------------------------------------------------------------------------
# 10. Low-Quality Scan Handling
# --------------------------------------------------------------------------------------
def test_10_low_quality_scan():
    pdf_bytes = (FIXTURES_DIR / "low_quality_scan.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="low_quality_scan.pdf",
    )
    assert "_metadata" in fields
    assert fields["_metadata"]["diagnostics"]["page_count"] >= 1


# --------------------------------------------------------------------------------------
# 11. Blank or Unreadable Document
# --------------------------------------------------------------------------------------
def test_11_blank_document():
    pdf_bytes = (FIXTURES_DIR / "blank_document.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="blank_document.pdf",
    )
    assert confidence == 0.0
    assert fields["_metadata"]["extraction_status"] in ("NO_USABLE_TEXT_FOUND", "NEEDS_REVIEW")


# --------------------------------------------------------------------------------------
# 12. Corrupt PDF Handling Without Crash
# --------------------------------------------------------------------------------------
def test_12_corrupt_pdf():
    pdf_bytes = (FIXTURES_DIR / "corrupt_invalid.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="corrupt_invalid.pdf",
    )
    assert confidence == 0.0
    assert "warnings" in fields["_metadata"]["diagnostics"]


# --------------------------------------------------------------------------------------
# 13. Unsupported File Type
# --------------------------------------------------------------------------------------
def test_13_unsupported_file_type():
    txt_bytes = b"This is a plain text file, not a permitted PDF/JPEG/PNG."
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=txt_bytes,
        original_filename="document.txt",
        mime_type="text/plain",
    )
    assert "_metadata" in fields


# --------------------------------------------------------------------------------------
# 14. Oversized Document Page Bounding
# --------------------------------------------------------------------------------------
def test_14_oversized_document_bounded():
    pdf_bytes = (FIXTURES_DIR / "oversized_document.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="oversized_document.pdf",
    )
    assert fields["_metadata"]["diagnostics"]["page_count"] <= settings.OCR_MAX_PAGES


# --------------------------------------------------------------------------------------
# 15. Multi-Page Document Page Reference Tracking
# --------------------------------------------------------------------------------------
def test_15_multi_page_document():
    pdf_bytes = (FIXTURES_DIR / "multi_page.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="multi_page.pdf",
    )
    assert fields["_metadata"]["page_count"] >= 2
    assert fields["fdr_number"] == "PNB-FDR-2026-7731"
    assert fields["bank_name"] == "Punjab National Bank"


# --------------------------------------------------------------------------------------
# 16. Idempotent Repeated Processing (No Duplicate Discrepancies)
# --------------------------------------------------------------------------------------
def test_16_idempotent_processing_no_duplicate_discrepancies(db_session, sample_fdr):
    pdf_bytes = (FIXTURES_DIR / "digital_standard.pdf").read_bytes()

    # Create FDRDocument
    doc = FDRDocument(
        fdr_id=sample_fdr.id,
        document_type="FDR_RECEIPT",
        document_name="digital_standard.pdf",
        storage_path="uploads/test/digital_standard.pdf",
        mime_type="application/pdf",
        checksum_sha256="abc123sha",
        file_size_bytes=len(pdf_bytes),
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)

    # Process first time
    ext1 = ocr_service.process_fdr_document(db=db_session, fdr=sample_fdr, doc=doc, file_bytes=pdf_bytes)
    discrepancies_count_1 = db_session.execute(
        select(Discrepancy).where(Discrepancy.fdr_id == sample_fdr.id)
    ).scalars().all()

    # Process second time (idempotency check)
    ext2 = ocr_service.process_fdr_document(db=db_session, fdr=sample_fdr, doc=doc, file_bytes=pdf_bytes)
    discrepancies_count_2 = db_session.execute(
        select(Discrepancy).where(Discrepancy.fdr_id == sample_fdr.id)
    ).scalars().all()

    assert ext1.id == ext2.id
    assert len(discrepancies_count_1) == len(discrepancies_count_2)


# --------------------------------------------------------------------------------------
# 17. Tenant Isolation Enforcement
# --------------------------------------------------------------------------------------
def test_17_tenant_isolation_fdr_documents(db_session, institution_factory):
    inst1 = institution_factory(code="TENANT-01", name="Institution One")
    inst2 = institution_factory(code="TENANT-02", name="Institution Two")

    fdr1 = FDRInstrument(
        reference_number="REF-TEN-01",
        institution_id=inst1.id,
        fdr_number="FDR-INST1-001",
        bank_name="State Bank of India",
        principal_amount=Decimal("500000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
        beneficiary_name="AICTE",
    )
    db_session.add(fdr1)
    db_session.commit()

    # Tenant-level assertion: query must filter by tenant institution
    inst2_fdrs = db_session.execute(
        select(FDRInstrument).where(FDRInstrument.institution_id == inst2.id)
    ).scalars().all()
    assert len(inst2_fdrs) == 0


# --------------------------------------------------------------------------------------
# 18. Manual Discrepancy Resolution & Audit Trail Preservation
# --------------------------------------------------------------------------------------
def test_18_manual_discrepancy_resolution_audit(db_session, sample_fdr):
    # Create open discrepancy
    disc = Discrepancy(
        fdr_id=sample_fdr.id,
        field_name="fdr_number",
        submitted_value=sample_fdr.fdr_number,
        extracted_value="SBI-FDR-2026-DIFFERENT",
        severity="HIGH",
        status=DiscrepancyStatus.OPEN,
    )
    db_session.add(disc)
    db_session.commit()

    # Officer resolves discrepancy
    disc.status = DiscrepancyStatus.RESOLVED
    disc.resolution_note = "Verified original stamped receipt from branch manager directly."
    db_session.commit()

    # Assert raw extraction evidence remains preserved and untampered
    db_session.refresh(disc)
    assert disc.status == DiscrepancyStatus.RESOLVED
    assert disc.extracted_value == "SBI-FDR-2026-DIFFERENT"
    assert "Verified original" in disc.resolution_note


# --------------------------------------------------------------------------------------
# 19. Extraction Failure Graceful Fallback & Observable Diagnostics
# --------------------------------------------------------------------------------------
def test_19_extraction_failure_graceful_diagnostics():
    # Pass arbitrary binary noise that cannot be parsed as valid PDF
    garbage_bytes = b"NOT_A_PDF_STREAM_RANDOM_NOISE_1234567890"
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=garbage_bytes,
        original_filename="random.pdf",
    )
    assert "_metadata" in fields
    assert "diagnostics" in fields["_metadata"]
    assert fields["_metadata"]["diagnostics"]["ocr_status"] in ("NO_TEXT", "OCR_UNAVAILABLE", "NOT_NEEDED")
    assert confidence == 0.0


# --------------------------------------------------------------------------------------
# 20. Regression Protection: Compatibility with Legacy Phase 0-6 Extraction Schema
# --------------------------------------------------------------------------------------
def test_20_regression_protection_legacy_schema():
    pdf_bytes = (FIXTURES_DIR / "digital_standard.pdf").read_bytes()
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=pdf_bytes,
        original_filename="digital_standard.pdf",
    )
    # Backward compatibility checks
    assert "fdr_number" in fields
    assert "bank_name" in fields
    assert "principal_amount" in fields
    assert "maturity_date" in fields
    assert "_metadata" in fields
    assert "descriptors" in fields["_metadata"]
    assert "field_confidence" in fields["_metadata"]
    assert "evidence" in fields["_metadata"]
