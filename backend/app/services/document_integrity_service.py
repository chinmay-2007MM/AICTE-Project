from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union
import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import enforce_institution_scope
from app.models.fdr import FDRDocument, FDRInstrument
from app.models.user import User
from app.services.audit_service import record_audit_event
from app.services.storage_service import storage_service

logger = logging.getLogger("aicte-fdr-portal.document-integrity")


class DocumentIntegrityService:
    """
    Cryptographic document integrity verification service enforcing SHA-256 baseline hashing,
    streaming chunked digest computation, mismatch discrepancy detection, and tamper-evident audit logging.
    """

    CHUNK_SIZE = 65536  # 64 KB streaming buffer

    @staticmethod
    def compute_sha256_stream(file_path: Union[str, Path]) -> str:
        """
        Streamingly computes SHA-256 digest from a file path using 64 KB chunks to preserve memory.
        """
        hasher = hashlib.sha256()
        path = Path(file_path)
        with open(path, "rb") as f:
            while chunk := f.read(DocumentIntegrityService.CHUNK_SIZE):
                hasher.update(chunk)
        return hasher.hexdigest().lower()

    @staticmethod
    def compute_sha256_bytes(file_bytes: bytes) -> str:
        """Computes SHA-256 digest directly from in-memory bytes."""
        return hashlib.sha256(file_bytes).hexdigest().lower()

    def verify_document_integrity(
        self,
        db: Session,
        document_id: uuid.UUID,
        actor: User,
    ) -> Dict[str, Any]:
        """
        Verifies the cryptographic integrity of an uploaded document against its stored baseline hash.
        Never overwrites baseline hashes upon mismatch.
        """
        doc = db.get(FDRDocument, document_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID {document_id} not found.",
            )

        fdr = db.get(FDRInstrument, doc.fdr_id)
        if not fdr:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Parent FDR instrument not found.",
            )

        # Enforce multi-tenant institution authorization
        enforce_institution_scope(actor, fdr.institution_id)

        now = datetime.now(timezone.utc)
        expected_hash = doc.checksum_sha256.lower() if doc.checksum_sha256 else None
        algorithm = doc.hash_algorithm or "sha256"

        # Case 1: Missing storage path in record
        if not doc.storage_path:
            doc.integrity_status = "FILE_UNAVAILABLE"
            doc.last_verified_at = now
            doc.integrity_remarks = "No storage file key is recorded in document metadata."
            db.commit()
            return {
                "document_id": doc.id,
                "fdr_id": fdr.id,
                "document_name": doc.document_name,
                "status": "FILE_UNAVAILABLE",
                "hash_algorithm": algorithm,
                "expected_hash": expected_hash,
                "computed_hash": None,
                "is_valid": False,
                "file_size_bytes": doc.file_size_bytes,
                "verified_at": now,
                "remarks": doc.integrity_remarks,
            }

        # Resolve physical storage file path
        resolved_file = (storage_service.base_dir / doc.storage_path).resolve()

        # Path traversal guard
        if not str(resolved_file).startswith(str(storage_service.base_dir.resolve())):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: path traversal attempt detected.",
            )

        # Case 2: File missing on disk
        if not resolved_file.exists() or not resolved_file.is_file():
            doc.integrity_status = "FILE_UNAVAILABLE"
            doc.last_verified_at = now
            doc.integrity_remarks = f"Physical file '{doc.storage_path}' is missing from document storage."
            db.commit()

            record_audit_event(
                db=db,
                action="DOCUMENT_INTEGRITY_FILE_MISSING",
                target_type="document",
                target_id=str(doc.id),
                actor=actor,
                event_metadata={
                    "fdr_id": str(fdr.id),
                    "document_id": str(doc.id),
                    "storage_path": doc.storage_path,
                },
            )
            db.commit()

            return {
                "document_id": doc.id,
                "fdr_id": fdr.id,
                "document_name": doc.document_name,
                "status": "FILE_UNAVAILABLE",
                "hash_algorithm": algorithm,
                "expected_hash": expected_hash,
                "computed_hash": None,
                "is_valid": False,
                "file_size_bytes": doc.file_size_bytes,
                "verified_at": now,
                "remarks": doc.integrity_remarks,
            }

        # Case 3: Stream and calculate physical file SHA-256
        actual_size = resolved_file.stat().st_size
        computed_hash = self.compute_sha256_stream(resolved_file)

        # Case 4: No baseline hash on record
        if not expected_hash:
            doc.integrity_status = "UNVERIFIED"
            doc.last_verified_at = now
            doc.integrity_remarks = "Document has no initial cryptographic baseline checksum on record."
            db.commit()
            return {
                "document_id": doc.id,
                "fdr_id": fdr.id,
                "document_name": doc.document_name,
                "status": "UNVERIFIED",
                "hash_algorithm": algorithm,
                "expected_hash": None,
                "computed_hash": computed_hash,
                "is_valid": False,
                "file_size_bytes": actual_size,
                "verified_at": now,
                "remarks": doc.integrity_remarks,
            }

        # Case 5: Hash MATCH -> VERIFIED
        if computed_hash == expected_hash:
            doc.integrity_status = "VERIFIED"
            doc.is_verified = True
            doc.last_verified_at = now
            doc.integrity_remarks = "Cryptographic integrity verified: physical file matches baseline SHA-256 digest."
            doc.file_size_bytes = actual_size
            db.commit()

            record_audit_event(
                db=db,
                action="DOCUMENT_INTEGRITY_VERIFIED",
                target_type="document",
                target_id=str(doc.id),
                actor=actor,
                event_metadata={
                    "fdr_id": str(fdr.id),
                    "document_id": str(doc.id),
                    "hash_algorithm": algorithm,
                    "sha256": computed_hash,
                    "file_size_bytes": actual_size,
                },
            )
            db.commit()

            return {
                "document_id": doc.id,
                "fdr_id": fdr.id,
                "document_name": doc.document_name,
                "status": "VERIFIED",
                "hash_algorithm": algorithm,
                "expected_hash": expected_hash,
                "computed_hash": computed_hash,
                "is_valid": True,
                "file_size_bytes": actual_size,
                "verified_at": now,
                "remarks": doc.integrity_remarks,
            }

        # Case 6: Hash MISMATCH -> MISMATCH
        # CRITICAL RULE: NEVER overwrite doc.checksum_sha256 with computed_hash!
        doc.integrity_status = "MISMATCH"
        doc.is_verified = False
        doc.last_verified_at = now
        doc.integrity_remarks = (
            f"SECURITY ALERT: Cryptographic MISMATCH detected! Stored baseline hash ({expected_hash}) "
            f"does not match computed physical file digest ({computed_hash})."
        )
        doc.file_size_bytes = actual_size
        db.commit()

        # Tamper-evident incident audit logging
        record_audit_event(
            db=db,
            action="DOCUMENT_INTEGRITY_MISMATCH",
            target_type="document",
            target_id=str(doc.id),
            actor=actor,
            event_metadata={
                "fdr_id": str(fdr.id),
                "document_id": str(doc.id),
                "expected_hash": expected_hash,
                "computed_hash": computed_hash,
                "hash_algorithm": algorithm,
                "storage_path": doc.storage_path,
                "file_size_bytes": actual_size,
            },
        )
        db.commit()

        logger.warning(
            f"DOCUMENT INTEGRITY MISMATCH detected for document {doc.id} (FDR {fdr.id}). "
            f"Baseline: {expected_hash}, Computed: {computed_hash}"
        )

        return {
            "document_id": doc.id,
            "fdr_id": fdr.id,
            "document_name": doc.document_name,
            "status": "MISMATCH",
            "hash_algorithm": algorithm,
            "expected_hash": expected_hash,
            "computed_hash": computed_hash,
            "is_valid": False,
            "file_size_bytes": actual_size,
            "verified_at": now,
            "remarks": doc.integrity_remarks,
        }


document_integrity_service = DocumentIntegrityService()
