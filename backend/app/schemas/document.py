from datetime import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict
from app.models.fdr import DocumentReviewStatus


class DocumentResponse(BaseModel):
    id: uuid.UUID
    fdr_id: uuid.UUID
    uploaded_by: Optional[uuid.UUID] = None
    document_name: str
    document_type: str
    mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    checksum_sha256: Optional[str] = None
    hash_algorithm: str = "sha256"
    integrity_status: str = "UNVERIFIED"
    last_verified_at: Optional[datetime] = None
    integrity_remarks: Optional[str] = None
    is_verified: bool
    review_status: DocumentReviewStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentIntegrityResponse(BaseModel):
    document_id: uuid.UUID
    fdr_id: uuid.UUID
    document_name: str
    status: str  # VERIFIED, MISMATCH, UNVERIFIED, FILE_UNAVAILABLE
    hash_algorithm: str = "sha256"
    expected_hash: Optional[str] = None
    computed_hash: Optional[str] = None
    is_valid: bool
    file_size_bytes: Optional[int] = None
    verified_at: datetime
    remarks: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ExtractionResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    engine: str
    extracted_fields: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None
    provenance_text: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
