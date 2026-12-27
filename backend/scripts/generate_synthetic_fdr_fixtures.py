"""
Synthetic FDR Fixture Generator for FDRPravah Document Extraction & OCR Evaluation.

Generates 14 realistic, synthetic test fixtures with independently defined ground truth:
1. digital_standard.pdf - Digital PDF with standard SBI FDR terms and embedded text.
2. scanned_ocr.pdf - Scanned raster PDF rendered via PIL at 300 DPI.
3. multi_page.pdf - 2-page document (Page 1: Terms, Page 2: AICTE joint-lien endorsement).
4. table_layout.pdf - Tabular grid layout with columns for deposit parameters.
5. indian_currency.pdf - Indian numbering format (INR 25,00,000.00 / Rs. 25,00,000/-).
6. leading_zeros.pdf - Fixed deposit number with leading zeros (00000049281726).
7. multiple_dates_amounts.pdf - Multiple dates (Booking, Value, Maturity) and amounts (Principal, Interest, Maturity Proceeds).
8. missing_optional_fields.pdf - Core fields present but missing branch IFSC and interest rate.
9. ambiguous_conflicting.pdf - Ambiguous receipt numbers on the same page.
10. low_quality_scan.pdf - Low contrast, noisy scanned image PDF.
11. blank_document.pdf - Blank 1-page document with zero text.
12. corrupt_invalid.pdf - Malformed / broken PDF bytes.
13. unsupported_format.txt - Non-PDF/image plain text file.
14. oversized_document.pdf - Oversized document (> 10MB).
"""

from decimal import Decimal
import io
import json
import os
from pathlib import Path
try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "fdr_documents"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def build_digital_pdf(pages_lines: list[list[str]]) -> bytes:
    """Builds a strictly valid PDF 1.4 byte stream containing multiple pages with Type1 Helvetica font."""
    body = [b"%PDF-1.4\n"]
    offsets = []

    # Object 1: Catalog
    offsets.append(sum(len(b) for b in body))
    body.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

    page_obj_ids = [3 + i * 2 for i in range(len(pages_lines))]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    # Object 2: Pages
    offsets.append(sum(len(b) for b in body))
    body.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(pages_lines)} >>\nendobj\n".encode("latin1"))

    # Shared Font Object
    font_id = 3 + len(pages_lines) * 2
    offsets.append(sum(len(b) for b in body))
    body.append(f"{font_id} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n".encode("latin1"))

    for i, lines in enumerate(pages_lines):
        page_id = 3 + i * 2
        content_id = page_id + 1

        # Text stream
        stream = "BT\n/F1 11 Tf\n"
        y = 720
        for line in lines:
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream += f"50 {y} Td ({safe}) Tj\n-50 {-y} Td\n"
            y -= 22
        stream += "ET\n"
        s_bytes = stream.encode("latin1")

        # Page object
        offsets.append(sum(len(b) for b in body))
        body.append(
            f"{page_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>\nendobj\n".encode("latin1")
        )

        # Content stream object
        offsets.append(sum(len(b) for b in body))
        body.append(
            f"{content_id} 0 obj\n<< /Length {len(s_bytes)} >>\nstream\n".encode("latin1")
            + s_bytes
            + b"endstream\nendobj\n"
        )

    # Cross-reference table
    total_objects = 1 + len(offsets)
    xref_pos = sum(len(b) for b in body)
    xref = f"xref\n0 {total_objects}\n0000000000 65535 f \n"
    for o in offsets:
        xref += f"{o:010d} 00000 n \n"
    trailer = f"trailer\n<< /Size {total_objects} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    body.append(xref.encode("latin1"))
    body.append(trailer.encode("latin1"))
    return b"".join(body)


def render_image_pdf(lines: list[str], quality: str = "clean") -> bytes:
    """Renders text into a high-resolution PIL image and exports as PDF."""
    if not HAS_PIL:
        return build_digital_pdf([lines])
    width, height = 1240, 1754  # A4 at ~150 DPI
    bg_color = (255, 255, 255) if quality == "clean" else (240, 238, 230)
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Draw decorative certificate border
    draw.rectangle([(40, 40), (width - 40, height - 40)], outline=(180, 180, 180), width=3)
    draw.rectangle([(50, 50), (width - 50, height - 50)], outline=(40, 40, 40), width=1)

    y = 100
    for line in lines:
        text_color = (15, 15, 15) if quality == "clean" else (90, 85, 80)
        draw.text((80, y), line, fill=text_color)
        y += 45

    if quality == "noisy":
        import random
        # Add salt-and-pepper noise for low-quality scan fixture
        pixels = img.load()
        for _ in range(5000):
            rx = random.randint(0, width - 1)
            ry = random.randint(0, height - 1)
            pixels[rx, ry] = (160, 160, 160)

    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=150.0)
    return buf.getvalue()


def generate_all_fixtures():
    ground_truth = {}

    # 1. Digital Standard
    doc1_lines = [
        "STATE BANK OF INDIA - TERM DEPOSIT RECEIPT",
        "Branch: Nariman Point, Mumbai | IFSC: SBIN0001234",
        "FDR Number: SBI-FDR-2026-8801",
        "Principal Amount: Rs. 500,000.00",
        "Currency: INR",
        "Rate of Interest: 7.25% p.a.",
        "Issue Date: 10/01/2026",
        "Maturity Date: 10/01/2031",
        "Depositor / Institution: COEP Technological University",
        "Joint Holder: Member Secretary, AICTE (Lien Marked)",
        "Under AICTE Security Deposit Regulatory Scheme.",
    ]
    pdf1 = build_digital_pdf([doc1_lines])
    (FIXTURES_DIR / "digital_standard.pdf").write_bytes(pdf1)
    ground_truth["digital_standard.pdf"] = {
        "bank_name": "State Bank of India",
        "branch_name": "Nariman Point",
        "ifsc_code": "SBIN0001234",
        "fdr_number": "SBI-FDR-2026-8801",
        "principal_amount": "500000.00",
        "currency": "INR",
        "issue_date": "2026-01-10",
        "maturity_date": "2031-01-10",
        "interest_rate": "7.25",
        "beneficiary": "COEP Technological University",
        "has_aicte_joint_lien": True,
        "review_required": False,
    }

    # 2. Scanned OCR
    doc2_lines = [
        "CANARA BANK - FIXED DEPOSIT CERTIFICATE",
        "Branch: Shivaji Road, Pune | IFSC: CNRB0002345",
        "Certificate No: CAN-FDR-2026-4402",
        "Principal Amount: Rs. 15,00,000.00",
        "Currency: INR",
        "Interest Rate: 7.50% p.a.",
        "Date of Issue: 15/02/2026",
        "Maturity Date: 15/02/2031",
        "Beneficiary: VJTI Mumbai / Member Secretary AICTE",
        "Lien marked in favour of AICTE New Delhi.",
    ]
    pdf2 = render_image_pdf(doc2_lines, quality="clean")
    (FIXTURES_DIR / "scanned_ocr.pdf").write_bytes(pdf2)
    ground_truth["scanned_ocr.pdf"] = {
        "bank_name": "Canara Bank",
        "branch_name": "Shivaji Road",
        "fdr_number": "CAN-FDR-2026-4402",
        "principal_amount": "1500000.00",
        "currency": "INR",
        "issue_date": "2026-02-15",
        "maturity_date": "2031-02-15",
        "interest_rate": "7.50",
        "has_aicte_joint_lien": True,
        "review_required": False,
    }

    # 3. Multi-page
    page1 = [
        "PUNJAB NATIONAL BANK - TERM DEPOSIT RECEIPT (PAGE 1 OF 2)",
        "Branch: Connaught Place, New Delhi",
        "Fixed Deposit Receipt No: PNB-FDR-2026-7731",
        "Deposit Principal: Rs. 2,000,000.00",
        "Issue Date: 01/03/2026",
        "Maturity Date: 01/03/2031",
        "Interest Rate: 7.10% p.a.",
        "Depositor: Delhi Technological University",
    ]
    page2 = [
        "PUNJAB NATIONAL BANK - REGULATORY ENDORSEMENT (PAGE 2 OF 2)",
        "Regarding FDR No: PNB-FDR-2026-7731",
        "Lien Conditions: Irrevocable lien marked in favour of Member Secretary, AICTE.",
        "Joint Holder: AICTE Security Deposit Bureau",
        "Premature withdrawal or encumbrance release strictly prohibited without dual authorization.",
    ]
    pdf3 = build_digital_pdf([page1, page2])
    (FIXTURES_DIR / "multi_page.pdf").write_bytes(pdf3)
    ground_truth["multi_page.pdf"] = {
        "bank_name": "Punjab National Bank",
        "branch_name": "Connaught Place",
        "fdr_number": "PNB-FDR-2026-7731",
        "principal_amount": "2000000.00",
        "issue_date": "2026-03-01",
        "maturity_date": "2031-03-01",
        "interest_rate": "7.10",
        "page_count": 2,
        "has_aicte_joint_lien": True,
    }

    # 4. Table Layout
    table_lines = [
        "HDFC BANK - FIXED DEPOSIT SUMMARY SCHEDULE",
        "Branch: MG Road, Bengaluru | IFSC: HDFC0000128",
        "+---------------------------------------------------------------+",
        "| Parameter Name             | Certificate Details             |",
        "+---------------------------------------------------------------+",
        "| Fixed Deposit Receipt No   | HDFC-FDR-2026-9904              |",
        "| Principal Amount (INR)     | 3,500,000.00                    |",
        "| Date of Issue              | 20/01/2026                      |",
        "| Date of Maturity           | 20/01/2031                      |",
        "| Annual Interest Rate       | 7.60%                           |",
        "| Account Holder / Trustee   | AICTE Joint Account             |",
        "+---------------------------------------------------------------+",
    ]
    pdf4 = build_digital_pdf([table_lines])
    (FIXTURES_DIR / "table_layout.pdf").write_bytes(pdf4)
    ground_truth["table_layout.pdf"] = {
        "bank_name": "HDFC Bank",
        "branch_name": "MG Road",
        "fdr_number": "HDFC-FDR-2026-9904",
        "principal_amount": "3500000.00",
        "issue_date": "2026-01-20",
        "maturity_date": "2031-01-20",
        "interest_rate": "7.60",
    }

    # 5. Indian Currency Format
    curr_lines = [
        "BANK OF BARODA - SECURITY DEPOSIT RECEIPT",
        "Branch: Alkapuri, Vadodara",
        "FDR No: BOB-2026-IN-4921",
        "Principal Amount: INR 25,00,000.00",
        "Rupees in Words: INR Twenty Five Lakhs Only",
        "Rate of Interest: 7.40% p.a.",
        "Issue Date: 05/02/2026",
        "Maturity Date: 05/02/2031",
        "Favor of: Member Secretary AICTE / Parul University",
    ]
    pdf5 = build_digital_pdf([curr_lines])
    (FIXTURES_DIR / "indian_currency.pdf").write_bytes(pdf5)
    ground_truth["indian_currency.pdf"] = {
        "bank_name": "Bank of Baroda",
        "fdr_number": "BOB-2026-IN-4921",
        "principal_amount": "2500000.00",
        "currency": "INR",
        "issue_date": "2026-02-05",
        "maturity_date": "2031-02-05",
    }

    # 6. Leading Zeros Identifier
    leading_lines = [
        "UNION BANK OF INDIA - TERM DEPOSIT CONFIRMATION",
        "Branch: Deccan Gymkhana, Pune",
        "Deposit Receipt No: 00000049281726",
        "Deposit Sum: Rs. 1,000,000.00",
        "Booking Date: 12/01/2026",
        "Maturity Date: 12/01/2031",
        "Holder: AICTE & MIT World Peace University Joint",
    ]
    pdf6 = build_digital_pdf([leading_lines])
    (FIXTURES_DIR / "leading_zeros.pdf").write_bytes(pdf6)
    ground_truth["leading_zeros.pdf"] = {
        "bank_name": "Union Bank of India",
        "fdr_number": "00000049281726",
        "principal_amount": "1000000.00",
        "issue_date": "2026-01-12",
        "maturity_date": "2031-01-12",
    }

    # 7. Multiple Dates and Monetary Amounts
    multi_dates_lines = [
        "ICICI BANK - FIXED DEPOSIT ADVICE",
        "Branch: Bandra Kurla Complex, Mumbai",
        "Receipt Number: ICICI-FDR-2026-6192",
        "Application Date: 28/12/2025",
        "Value Date / Issue Date: 05/01/2026",
        "Maturity Date: 05/01/2031",
        "Principal Amount: Rs. 1,000,000.00",
        "Total Interest Payable: Rs. 415,000.00",
        "Maturity Proceeds: Rs. 1,415,000.00",
        "TDS Applicable: Rs. 0.00",
        "Joint Holder: Member Secretary AICTE",
    ]
    pdf7 = build_digital_pdf([multi_dates_lines])
    (FIXTURES_DIR / "multiple_dates_amounts.pdf").write_bytes(pdf7)
    ground_truth["multiple_dates_amounts.pdf"] = {
        "bank_name": "ICICI Bank",
        "fdr_number": "ICICI-FDR-2026-6192",
        "principal_amount": "1000000.00",
        "issue_date": "2026-01-05",
        "maturity_date": "2031-01-05",
    }

    # 8. Missing Optional Fields
    missing_lines = [
        "INDIAN BANK - DEPOSIT RECEIPT",
        "Fixed Deposit No: IND-FDR-2026-3390",
        "Principal Amount: Rs. 750,000.00",
        "Issue Date: 14/01/2026",
        "Maturity Date: 14/01/2031",
        "Depositor: AICTE Security Account",
    ]
    pdf8 = build_digital_pdf([missing_lines])
    (FIXTURES_DIR / "missing_optional_fields.pdf").write_bytes(pdf8)
    ground_truth["missing_optional_fields.pdf"] = {
        "bank_name": "Indian Bank",
        "fdr_number": "IND-FDR-2026-3390",
        "principal_amount": "750000.00",
        "issue_date": "2026-01-14",
        "maturity_date": "2031-01-14",
        "branch_name": None,
        "ifsc_code": None,
        "interest_rate": None,
    }

    # 9. Ambiguous or Conflicting Values
    ambig_lines = [
        "CENTRAL BANK OF INDIA - AMBIGUOUS CERTIFICATE",
        "Branch: Camp, Pune",
        "Old Receipt No: CBI-OLD-110029",
        "New Ref No: CBI-NEW-994821",
        "Principal Amount: Rs. 600,000.00",
        "Issue Date: 10/01/2026",
        "Maturity Date: 10/01/2031",
    ]
    pdf9 = build_digital_pdf([ambig_lines])
    (FIXTURES_DIR / "ambiguous_conflicting.pdf").write_bytes(pdf9)
    ground_truth["ambiguous_conflicting.pdf"] = {
        "bank_name": "Central Bank of India",
        "principal_amount": "600000.00",
        "review_required": True,
    }

    # 10. Low Quality Scan
    pdf10 = render_image_pdf(doc2_lines, quality="noisy")
    (FIXTURES_DIR / "low_quality_scan.pdf").write_bytes(pdf10)
    ground_truth["low_quality_scan.pdf"] = {
        "bank_name": "Canara Bank",
        "fdr_number": "CAN-FDR-2026-4402",
        "is_scanned": True,
    }

    # 11. Blank Document
    blank_lines = [""]
    pdf11 = build_digital_pdf([blank_lines])
    (FIXTURES_DIR / "blank_document.pdf").write_bytes(pdf11)
    ground_truth["blank_document.pdf"] = {
        "expected_status": "NO_USABLE_TEXT_FOUND",
        "confidence": 0.0,
    }

    # 12. Corrupt / Invalid PDF
    (FIXTURES_DIR / "corrupt_invalid.pdf").write_bytes(b"%PDF-1.4\nBROKEN_HEADER_CORRUPTED_STREAM_RANDOM_GARBAGE_XYZ\n%%EOF")
    ground_truth["corrupt_invalid.pdf"] = {
        "expected_status": "PDF_TEXT_EXTRACTION_FAILED",
    }

    # 13. Unsupported Format (.txt)
    (FIXTURES_DIR / "unsupported_format.txt").write_text("This is an unallowed plain text document.", encoding="utf-8")
    ground_truth["unsupported_format.txt"] = {
        "expected_error": "Unsupported file extension",
    }

    # 14. Oversized Document (> 10MB)
    oversized_bytes = b"%PDF-1.4\n% " + (b"0" * (10 * 1024 * 1024 + 1024)) + b"\n%%EOF"
    (FIXTURES_DIR / "oversized_document.pdf").write_bytes(oversized_bytes)
    ground_truth["oversized_document.pdf"] = {
        "expected_error": "File exceeds maximum allowed size",
    }

    # Write ground truth JSON
    (FIXTURES_DIR / "ground_truth.json").write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")
    print(f"Generated 14 synthetic FDR test fixtures in {FIXTURES_DIR}")


if __name__ == "__main__":
    generate_all_fixtures()
