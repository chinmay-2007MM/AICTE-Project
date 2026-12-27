"""
Utility script to verify 16-parameter OCR extraction on real uploaded documents
and heal any stale / 0%-confidence Extraction rows in PostgreSQL.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from app.core.database import SessionLocal
from app.models.fdr import FDRDocument, FDRInstrument
from app.models.verification import Extraction
from app.services.ocr_service import ocr_service
from app.api.v1.documents import _resolve_or_materialize_doc_bytes

ALL_16_KEYS = [
    "bank_name",
    "branch_name",
    "ifsc_code",
    "fdr_number",
    "principal_amount",
    "currency",
    "issue_date",
    "maturity_date",
    "interest_rate",
    "tenure_months",
    "joint_with_aicte",
    "beneficiary",
    "account_number",
    "doc_type",
    "nominee",
    "remarks",
]


def verify_sample_uploads() -> None:
    storage_dir = Path(__file__).resolve().parents[1] / "storage" / "documents"
    targets = [
        "053c0f5d5ed8442da3c24c7c8343cdb9.png",
        "1dc502595ef54661b7211fc8fba59133.png",
        "330f2a77f3404435b5dd80d4bdb4bfec.png",
    ]
    for fname in targets:
        fpath = storage_dir / fname
        if not fpath.exists():
            continue
        fields, conf, _ = ocr_service.parse_document(fpath.read_bytes(), fname, "image/png")
        descs = fields.get("_metadata", {}).get("descriptors", {})
        missing = [k for k in ALL_16_KEYS if descs.get(k, {}).get("status") != "extracted"]
        print(f"=== {fname} | confidence={conf:.2f} | missing={missing} ===")
        for idx, k in enumerate(ALL_16_KEYS, 1):
            d = descs.get(k, {})
            val = fields.get(k)
            st = d.get("status", "missing")
            cf = round(float(d.get("confidence", 0.0)) * 100)
            print(f"  {idx:2d}. {k:<18} = {val!r:<42} [{st.upper()} {cf}%]")


def repair_database_extractions() -> None:
    db = SessionLocal()
    repaired = 0
    try:
        docs = db.execute(select(FDRDocument).order_by(FDRDocument.created_at.desc())).scalars().all()
        for doc in docs:
            fdr = db.get(FDRInstrument, doc.fdr_id)
            if not fdr or not doc.storage_path:
                continue
            ext = db.execute(
                select(Extraction).where(Extraction.document_id == doc.id).order_by(Extraction.created_at.desc())
            ).scalars().first()
            ef = (ext.extracted_fields or {}) if ext else {}
            needs_repair = (
                ext is None
                or float(ext.confidence or 0.0) == 0.0
                or ext.engine in ("pil-unavailable", "tesseract-unavailable", "empty", "none", "pypdf-digital-v2")
                or not ef.get("bank_name")
                or not ef.get("fdr_number")
                or not ef.get("principal_amount")
                or not ef.get("beneficiary")
            )
            if needs_repair:
                try:
                    file_bytes = _resolve_or_materialize_doc_bytes(db=db, fdr=fdr, doc=doc)
                    new_ext = ocr_service.process_and_compare(db=db, fdr=fdr, doc=doc, file_bytes=file_bytes)
                    db.commit()
                    repaired += 1
                    print(
                        f"Repaired doc={doc.id} ({doc.document_name}) -> engine={new_ext.engine}, confidence={float(new_ext.confidence or 0):.2f}"
                    )
                except Exception as exc:
                    db.rollback()
                    print(f"Skipped doc={doc.id} ({doc.document_name}): {exc}")
        print(f"Total database extractions repaired: {repaired}")
    finally:
        db.close()


if __name__ == "__main__":
    verify_sample_uploads()
    repair_database_extractions()

