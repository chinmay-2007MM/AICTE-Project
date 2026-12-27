"""
Comprehensive Image OCR and Table Extraction Pipeline Tests.
Verifies Docling TesseractCliOcrModel image processing, table extraction separation,
optical disambiguation, corrupt image safety, and API upload endpoint integration.
"""

from decimal import Decimal
import io
from pathlib import Path
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument, FDRStatus
from app.models.user import UserRole
from app.models.verification import Extraction
from app.services.ocr_service import OCRService, ocr_service

settings = get_settings()
FIXTURES_DIR = Path(__file__).parent / "fixtures" / "fdr_documents"


@pytest.fixture
def test_fdr(db_session, user_factory, institution_factory):
    inst = institution_factory(code="INST-IMG-01", name="Image Test Institute")
    user = user_factory(email="staff@imagetest.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-IMG-001",
        institution_id=inst.id,
        bank_name="TEST BANK",
        fdr_number="TESTFDR001234",
        principal_amount=Decimal("2500000.00"),
        currency="INR",
        issue_date="2026-01-15",
        maturity_date="2029-01-15",
        interest_rate=Decimal("7.00"),
        beneficiary_name="TEST INSTITUTION",
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.commit()
    db_session.refresh(fdr)
    return fdr, headers, inst, user


# --------------------------------------------------------------------------------------
# 1. End-to-End Image Upload & Key-Value Extraction via API
# --------------------------------------------------------------------------------------
def test_image_upload_and_extraction_synthetic_png(auth_client, test_fdr, db_session):
    fdr, headers, inst, user = test_fdr
    img_path = FIXTURES_DIR / "test_synthetic_fdr.png"
    assert img_path.exists(), "Synthetic test image must exist"
    img_bytes = img_path.read_bytes()

    files = {"file": ("test_synthetic_fdr.png", io.BytesIO(img_bytes), "image/png")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201, f"Upload failed: {res.text}"
    doc_data = res.json()
    doc_id = doc_data["id"]

    # Verify extraction record endpoint
    res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
    assert res_ext.status_code == 200, f"Extraction fetch failed: {res_ext.text}"
    ext_data = res_ext.json()

    extracted_fields = ext_data["extracted_fields"]
    # 1. Full text is extracted and accessible
    assert "full_text" in extracted_fields
    assert len(extracted_fields["full_text"]) > 50
    assert "TEST BANK" in extracted_fields["full_text"]
    assert "25,00,000" in extracted_fields["full_text"]

    # 2. Key-value document has separated tables output (empty list, not failure)
    assert "tables" in extracted_fields
    assert isinstance(extracted_fields["tables"], list)
    assert len(extracted_fields["tables"]) == 0

    # 3. Parsed structured fields
    assert extracted_fields["bank_name"] == "TEST BANK"
    assert extracted_fields["fdr_number"] == "TESTFDR001234"
    assert extracted_fields["principal_amount"] == "2500000.00"
    assert extracted_fields["issue_date"] == "2026-01-15"
    assert extracted_fields["maturity_date"] == "2029-01-15"
    assert extracted_fields["beneficiary_name"] == "TEST INSTITUTION"
    assert extracted_fields["ifsc_code"] == "TEST0001234"
    assert extracted_fields["interest_rate"] == "7.00"

    # 4. High confidence score
    assert ext_data["confidence"] >= 0.85


# --------------------------------------------------------------------------------------
# 2. End-to-End Tabular Image Upload & Table Separation via API
# --------------------------------------------------------------------------------------
def test_image_upload_and_extraction_tabular_png(auth_client, test_fdr, db_session):
    fdr, headers, inst, user = test_fdr
    img_path = FIXTURES_DIR / "test_tabular_fdr.png"
    assert img_path.exists(), "Tabular test image must exist"
    img_bytes = img_path.read_bytes()

    files = {"file": ("test_tabular_fdr.png", io.BytesIO(img_bytes), "image/png")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201, f"Upload failed: {res.text}"
    doc_id = res.json()["id"]

    res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
    assert res_ext.status_code == 200
    ext_data = res_ext.json()
    extracted_fields = ext_data["extracted_fields"]

    # Verify tabular extraction separation
    assert "tables" in extracted_fields
    assert len(extracted_fields["tables"]) >= 1
    table_item = extracted_fields["tables"][0]
    table_str = table_item["markdown"] if isinstance(table_item, dict) else str(table_item)
    assert "| Field | Value |" in table_str
    assert "TEST BANK" in table_str
    assert "TEST0001234" in table_str

    # Structured fields parsed from table
    assert extracted_fields["bank_name"] == "TEST BANK"
    assert extracted_fields["fdr_number"] == "TESTFDR001234"
    assert extracted_fields["principal_amount"] == "2500000.00"
    assert extracted_fields["ifsc_code"] == "TEST0001234"


# --------------------------------------------------------------------------------------
# 3. Optical Character Disambiguation (O vs 0)
# --------------------------------------------------------------------------------------
def test_optical_character_disambiguation():
    # FDR Number with 'O' instead of '0'
    text_fdr = "FIXED DEPOSIT RECEIPT NO: TESTFDRO01234\nAmount: Rs. 50,000"
    fdr_no, conf, ev, pno, ambig = ocr_service._extract_fdr_number(text_fdr)
    assert fdr_no == "TESTFDR001234"

    # IFSC Code with 'O' instead of '0' at 5th character
    text_ifsc = "IFSC Code: SBINOO12345"
    ifsc, conf, ev, pno = ocr_service._extract_ifsc_code(text_ifsc)
    assert ifsc == "SBIN0012345"


# --------------------------------------------------------------------------------------
# 4. Table Separation Does Not Flag Non-Tabular Image as Failure
# --------------------------------------------------------------------------------------
def test_non_tabular_image_not_flagged_as_ocr_failure():
    img_path = FIXTURES_DIR / "test_synthetic_fdr.png"
    img_bytes = img_path.read_bytes()

    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=img_bytes,
        original_filename="receipt.png",
        mime_type="image/png",
    )
    assert fields["tables"] == []
    assert fields["_metadata"]["extraction_status"] == "CONFIDENT"
    assert confidence >= 0.85
    # Warning list should not contain table absence errors
    assert not any("table" in str(w).lower() and "fail" in str(w).lower() for w in fields["_metadata"]["warnings"])


# --------------------------------------------------------------------------------------
# 5. Corrupt Image Byte Safety
# --------------------------------------------------------------------------------------
def test_corrupt_image_handled_safely(auth_client, test_fdr):
    fdr, headers, inst, user = test_fdr
    corrupt_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR_MALFORMED_HEADER_BYTES"

    # Storage validation or upload rejection
    files = {"file": ("corrupt.png", io.BytesIO(corrupt_png), "image/png")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    # Must reject safely (400 validation error or 422) or if processed, not crash 500
    assert res.status_code in (400, 422, 201)
    if res.status_code == 201:
        doc_id = res.json()["id"]
        res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
        assert res_ext.status_code == 200


# --------------------------------------------------------------------------------------
# 6. OCR Disabled Graceful Diagnostic
# --------------------------------------------------------------------------------------
def test_ocr_disabled_graceful_handling(monkeypatch):
    img_path = FIXTURES_DIR / "test_synthetic_fdr.png"
    img_bytes = img_path.read_bytes()

    monkeypatch.setattr(settings, "OCR_ENABLED", False)
    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=img_bytes,
        original_filename="receipt.png",
        mime_type="image/png",
    )
    assert "OCR_DISABLED" in fields["_metadata"]["diagnostics"]["ocr_status"]
    assert fields["full_text"] == ""
    assert confidence == 0.0


# --------------------------------------------------------------------------------------
# 7. Supplied Sample Image Extraction Verification (dummy_fdr_extraction_analysis.png)
# --------------------------------------------------------------------------------------
def test_supplied_sample_image_extraction_direct():
    """
    Verifies that the supplied real sample image (Dummy FDR Extraction Analysis (1).png)
    is properly recognized with non-empty raw text, high confidence, and exact field extraction
    for ABC Bank Limited, ABCD0001234, FDR/2024/567890, 100000.00, 2024-01-15, 6.50%, etc.
    """
    sample_path = FIXTURES_DIR / "dummy_fdr_extraction_analysis.png"
    assert sample_path.exists(), f"Sample image fixture must exist at {sample_path}"
    sample_bytes = sample_path.read_bytes()

    fields, confidence, provenance = ocr_service.parse_document(
        file_bytes=sample_bytes,
        original_filename="dummy_fdr_extraction_analysis.png",
        mime_type="image/png",
    )

    # 1. Non-empty OCR raw text
    assert fields["full_text"], "Raw extracted text must not be empty"
    assert len(fields["full_text"]) > 200, "Raw extracted text should contain substantial document content"
    assert "ABC Bank" in fields["full_text"] or "ABCD0001234" in fields["full_text"]

    # 2. Recognizable field values
    assert fields["bank_name"] == "ABC Bank Limited"
    assert fields["branch_name"] == "Connaught Place Branch"
    assert fields["ifsc_code"] == "ABCD0001234"
    assert fields["fdr_number"] == "FDR/2024/567890"
    assert fields["principal_amount"] == "100000.00"
    assert fields["currency"] == "INR"
    assert fields["issue_date"] == "2024-01-15"
    assert fields["maturity_date"] == "2027-01-15"
    assert fields["interest_rate"] == "6.50"
    assert str(fields["tenure_months"]) == "36"
    assert fields["beneficiary"] == "Mr. Rajesh Kumar"
    assert fields["account_number"] == "501001234567"
    assert fields["joint_with_aicte"] is False
    assert fields["doc_type"] == "Fixed Deposit Receipt"
    assert fields["nominee"] == "Mrs. Sneha Sharma"

    # 3. Overall confidence and status
    assert confidence >= 0.85, f"Expected high confidence, got {confidence}"
    metadata = fields.get("_metadata", {})
    assert metadata.get("extraction_status") == "CONFIDENT"

    # 4. Field descriptors verification
    descriptors = metadata.get("descriptors", {})
    assert len(descriptors) >= 16, "All 16 field descriptors should be present"
    for expected_key in [
        "bank_name", "branch_name", "ifsc_code", "fdr_number",
        "principal_amount", "currency", "issue_date", "maturity_date",
        "interest_rate", "tenure_months", "joint_with_aicte", "beneficiary",
        "account_number", "doc_type", "nominee", "remarks",
    ]:
        desc = descriptors.get(expected_key)
        assert desc is not None, f"Descriptor for {expected_key} must be present"
        assert desc["status"] == "extracted", f"Status for {expected_key} must be 'extracted', got {desc.get('status')}"
        assert desc["confidence"] > 0.0, f"Confidence for {expected_key} must be positive"
        assert desc["evidence_text"], f"Evidence snippet for {expected_key} must be non-empty"


# --------------------------------------------------------------------------------------
# 8. Supplied Sample Image End-to-End API Upload & Scrutiny Response
# --------------------------------------------------------------------------------------
def test_supplied_sample_image_api_upload_and_extraction(auth_client, test_fdr):
    """
    Verifies end-to-end API upload and scrutiny extraction endpoint for the supplied sample image.
    """
    fdr, headers, inst, user = test_fdr
    sample_path = FIXTURES_DIR / "dummy_fdr_extraction_analysis.png"
    assert sample_path.exists(), "Sample fixture must exist"
    sample_bytes = sample_path.read_bytes()

    files = {"file": ("dummy_fdr_extraction_analysis.png", io.BytesIO(sample_bytes), "image/png")}
    res = auth_client.post(f"/api/v1/fdrs/{fdr.id}/documents", files=files, headers=headers)
    assert res.status_code == 201, f"Upload failed: {res.text}"
    doc_id = res.json()["id"]

    res_ext = auth_client.get(f"/api/v1/fdrs/{fdr.id}/documents/{doc_id}/extractions", headers=headers)
    assert res_ext.status_code == 200, f"Extraction fetch failed: {res_ext.text}"
    ext_data = res_ext.json()

    extracted = ext_data["extracted_fields"]
    assert extracted["bank_name"] == "ABC Bank Limited"
    assert extracted["ifsc_code"] == "ABCD0001234"
    assert extracted["fdr_number"] == "FDR/2024/567890"
    assert extracted["principal_amount"] == "100000.00"
    assert extracted["issue_date"] == "2024-01-15"
    assert extracted["maturity_date"] == "2027-01-15"
    assert extracted["interest_rate"] == "6.50"
    assert ext_data["confidence"] >= 0.85

