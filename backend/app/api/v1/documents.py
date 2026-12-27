from datetime import datetime, timezone
import hashlib
import io
from typing import List
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument
from app.models.user import User, UserRole
from app.models.verification import Extraction
from app.schemas.document import DocumentIntegrityResponse, DocumentResponse, ExtractionResponse
from app.services.audit_service import record_audit_event
from app.services.document_integrity_service import document_integrity_service
from app.services.ocr_service import ocr_service
from app.services.storage_service import storage_service

router = APIRouter(prefix="/fdrs", tags=["Document Management"])
direct_doc_router = APIRouter(prefix="/documents", tags=["Document Management"])


def _resolve_or_materialize_doc_bytes(db: Session, fdr: FDRInstrument, doc: FDRDocument) -> bytes:
    """
    Safely loads document bytes from storage_service. If the document is a seeded synthetic
    placeholder (storage_path starting with 'documents/synth_') whose physical PDF was not yet
    written to disk, generates and persists a real, valid digital PDF receipt for that FDR.
    """
    if not doc.storage_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File storage key missing.")
    try:
        return storage_service.get_file_bytes(doc.storage_path)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND and (
            "synth_" in doc.storage_path or doc.storage_path.endswith("/receipt.pdf")
        ):
            pdf_bytes = ocr_service.generate_fdr_receipt_pdf_bytes(fdr=fdr, doc=doc)
            target_path = (storage_service.base_dir / doc.storage_path).resolve()
            if str(target_path).startswith(str(storage_service.base_dir.resolve())):
                target_path.parent.mkdir(parents=True, exist_ok=True)
                with open(target_path, "wb") as f:
                    f.write(pdf_bytes)
                doc.checksum_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
                doc.file_size_bytes = len(pdf_bytes)
                doc.mime_type = "application/pdf"
                db.flush()
                return pdf_bytes
        raise exc


@router.post(
    "/{fdr_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload Supporting Document",
    description="Securely uploads a supporting document (PDF/Image), computes SHA-256, and extracts candidate fields.",
)
async def upload_document(
    fdr_id: uuid.UUID,
    file: UploadFile = File(...),
    document_type: str = "FDR_RECEIPT",
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    # Read file content safely into memory
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    # Save to private storage with magic-byte validation
    rel_path, sha256_hash, file_size, validated_mime = storage_service.save_file(
        file_bytes=file_bytes,
        original_filename=file.filename or "uploaded_document.pdf",
        content_type=file.content_type or "application/pdf",
    )

    try:
        now = datetime.now(timezone.utc)
        doc = FDRDocument(
            id=uuid.uuid4(),
            fdr_id=fdr.id,
            uploaded_by=current_user.id,
            document_name=file.filename or "uploaded_document.pdf",
            document_type=document_type.upper().strip(),
            storage_path=rel_path,
            mime_type=validated_mime,
            file_size_bytes=file_size,
            checksum_sha256=sha256_hash,
            hash_algorithm="sha256",
            integrity_status="VERIFIED",
            last_verified_at=now,
            integrity_remarks="Baseline cryptographic hash generated and verified at upload.",
            is_verified=False,
            review_status=DocumentReviewStatus.NOT_REVIEWED,
        )
        db.add(doc)
        db.flush()

        # Run OCR & cross-field discrepancy detection
        ocr_service.process_and_compare(db=db, fdr=fdr, doc=doc, file_bytes=file_bytes)

        record_audit_event(
            db=db,
            action="DOCUMENT_UPLOADED",
            target_type="document",
            target_id=str(doc.id),
            actor=current_user,
            event_metadata={
                "fdr_id": str(fdr.id),
                "filename": doc.document_name,
                "sha256": sha256_hash,
                "file_size": file_size,
            },
        )
        db.commit()
        db.refresh(doc)
        return doc
    except Exception as e:
        db.rollback()
        storage_service.delete_file(rel_path)
        raise e


@router.get(
    "/{fdr_id}/documents",
    response_model=List[DocumentResponse],
    summary="List FDR Documents",
)
def list_fdr_documents(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    receipt_priority = case(
        (FDRDocument.document_type.in_(["FDR_RECEIPT", "FDR_COPY"]), 0),
        else_=1,
    )
    query = (
        select(FDRDocument)
        .where(FDRDocument.fdr_id == fdr_id)
        .order_by(receipt_priority.asc(), FDRDocument.created_at.desc())
    )
    return list(db.execute(query).scalars().all())


@router.get(
    "/{fdr_id}/documents/{document_id}/download",
    summary="Download Private Document",
    description="Streams document bytes with institution authorization checks and path traversal protection.",
)
def download_document(
    fdr_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    doc = db.get(FDRDocument, document_id)
    if not doc or doc.fdr_id != fdr.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not doc.storage_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File storage key missing.")

    # Ensure seeded synthetic receipts exist on disk before streaming
    _resolve_or_materialize_doc_bytes(db=db, fdr=fdr, doc=doc)

    record_audit_event(
        db=db,
        action="DOCUMENT_DOWNLOADED",
        target_type="document",
        target_id=str(doc.id),
        actor=current_user,
        event_metadata={"fdr_id": str(fdr.id), "filename": doc.document_name},
    )
    db.commit()

    media_type = doc.mime_type or "application/octet-stream"
    return StreamingResponse(
        storage_service.get_file_stream(doc.storage_path),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{doc.document_name}"'},
    )


@router.get(
    "/{fdr_id}/documents/{document_id}/extractions",
    response_model=ExtractionResponse,
    summary="Get Document Extraction Details",
    description="Retrieves candidate OCR fields, field-level confidence ratings, evidence snippets, and diagnostics.",
)
def get_document_extraction(
    fdr_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    doc = db.get(FDRDocument, document_id)
    if not doc or doc.fdr_id != fdr.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    extraction = db.execute(
        select(Extraction).where(Extraction.document_id == doc.id).order_by(Extraction.created_at.desc())
    ).scalars().first()

    # Auto-heal missing or stale failed OCR extractions (e.g. from when PIL/Tesseract was offline)
    ext_fields_dict = (extraction.extracted_fields or {}) if extraction else {}
    needs_auto_extract = (
        extraction is None
        or extraction.engine in ("pil-unavailable", "tesseract-unavailable", "empty", "none")
        or float(extraction.confidence or 0.0) == 0.0
        or not ext_fields_dict.get("bank_name")
        or not ext_fields_dict.get("fdr_number")
        or not ext_fields_dict.get("principal_amount")
    )
    if needs_auto_extract and doc.storage_path:
        try:
            file_bytes = _resolve_or_materialize_doc_bytes(db=db, fdr=fdr, doc=doc)
            extraction = ocr_service.process_and_compare(db=db, fdr=fdr, doc=doc, file_bytes=file_bytes)
            db.commit()
            db.refresh(extraction)
        except Exception:
            db.rollback()

    if not extraction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No extraction record found for this document.")

    return extraction


@router.get(
    "/{fdr_id}/documents/{document_id}/extraction-pdf",
    summary="Download Extracted OCR Table PDF Report",
    description="Generates and streams a clean, user-friendly PDF report containing the structured 16-parameter OCR extraction table and scrutiny comparison.",
)
def download_extraction_pdf(
    fdr_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    doc = db.get(FDRDocument, document_id)
    if not doc or doc.fdr_id != fdr.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    extraction = db.execute(
        select(Extraction).where(Extraction.document_id == doc.id).order_by(Extraction.created_at.desc())
    ).scalars().first()

    if not extraction or extraction.engine in ("pil-unavailable", "tesseract-unavailable", "empty", "none") or float(extraction.confidence or 0.0) == 0.0:
        file_bytes = _resolve_or_materialize_doc_bytes(db=db, fdr=fdr, doc=doc)
        extraction = ocr_service.process_and_compare(db=db, fdr=fdr, doc=doc, file_bytes=file_bytes)
        db.commit()
        db.refresh(extraction)

    pdf_bytes = ocr_service.generate_extraction_report_pdf(fdr=fdr, doc=doc, extraction=extraction)

    record_audit_event(
        db=db,
        action="OCR_EXTRACTION_PDF_DOWNLOADED",
        target_type="document",
        target_id=str(doc.id),
        actor=current_user,
        event_metadata={"fdr_id": str(fdr.id), "reference_number": fdr.reference_number},
    )
    db.commit()

    safe_ref = (fdr.reference_number or str(fdr.id)).replace("/", "_")
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="OCR_Extraction_Report_{safe_ref}.pdf"'},
    )


@router.post(
    "/{fdr_id}/documents/{document_id}/extract",
    response_model=ExtractionResponse,
    summary="Reprocess Document Extraction",
    description="Re-runs the staged OCR and field extraction pipeline on an existing document, idempotently updating extractions and discrepancies.",
)
def reprocess_document_extraction(
    fdr_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(
        require_roles(
            UserRole.INSTITUTION_STAFF,
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    doc = db.get(FDRDocument, document_id)
    if not doc or doc.fdr_id != fdr.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not doc.storage_path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Document storage path is missing.")

    # Read stored file bytes safely (materializing synthetic receipt if seeded)
    file_bytes = _resolve_or_materialize_doc_bytes(db=db, fdr=fdr, doc=doc)

    extraction = ocr_service.process_and_compare(db=db, fdr=fdr, doc=doc, file_bytes=file_bytes)

    record_audit_event(
        db=db,
        action="DOCUMENT_EXTRACTION_REPROCESSED",
        target_type="document",
        target_id=str(doc.id),
        actor=current_user,
        event_metadata={"fdr_id": str(fdr.id), "engine": extraction.engine, "confidence": float(extraction.confidence or 0.0)},
    )
    db.commit()
    db.refresh(extraction)
    return extraction


@router.post(
    "/{fdr_id}/documents/{document_id}/verify-integrity",
    response_model=DocumentIntegrityResponse,
    summary="Verify Document Cryptographic Integrity (FDR scoped)",
    description="Streamingly computes the SHA-256 digest of stored document bytes and verifies against the baseline hash.",
)
def verify_document_integrity_scoped(
    fdr_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(FDRDocument, document_id)
    if not doc or doc.fdr_id != fdr_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found for this FDR.")
    return document_integrity_service.verify_document_integrity(
        db=db,
        document_id=document_id,
        actor=current_user,
    )


@direct_doc_router.post(
    "/{document_id}/verify-integrity",
    response_model=DocumentIntegrityResponse,
    summary="Verify Document Cryptographic Integrity",
    description="Streamingly computes the SHA-256 digest of stored document bytes and verifies against the baseline hash.",
)
def verify_document_integrity_direct(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_integrity_service.verify_document_integrity(
        db=db,
        document_id=document_id,
        actor=current_user,
    )


