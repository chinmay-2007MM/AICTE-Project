from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models.fdr import DocumentReviewStatus, FDRStatus, SourceVerificationStatus


class FDRCreate(BaseModel):
    reference_number: str = Field(..., min_length=3, max_length=50, description="Unique internal portal reference")
    institution_id: uuid.UUID
    bank_name: str = Field(..., min_length=2, max_length=200)
    branch_name: Optional[str] = None
    branch_code: Optional[str] = None
    ifsc_code: Optional[str] = None
    fdr_number: str = Field(..., min_length=3, max_length=100, description="Bank instrument account/receipt number")
    principal_amount: Decimal = Field(..., gt=0, decimal_places=2, description="Exact principal deposit amount")
    currency: str = Field("INR", max_length=10)
    issue_date: date
    maturity_date: date
    interest_rate: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    beneficiary_name: str = Field("Member Secretary, AICTE", max_length=255)
    joint_holder_name: Optional[str] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "FDRCreate":
        if self.maturity_date < self.issue_date:
            raise ValueError("Maturity date must be on or after issue date.")
        return self


class FDRUpdate(BaseModel):
    branch_name: Optional[str] = None
    branch_code: Optional[str] = None
    ifsc_code: Optional[str] = None
    interest_rate: Optional[Decimal] = Field(None, ge=0)
    joint_holder_name: Optional[str] = None


class FDRResponse(BaseModel):
    id: uuid.UUID
    reference_number: str
    institution_id: uuid.UUID
    bank_name: str
    branch_name: Optional[str] = None
    branch_code: Optional[str] = None
    ifsc_code: Optional[str] = None
    fdr_number: str
    principal_amount: Decimal
    currency: str
    issue_date: date
    maturity_date: date
    interest_rate: Optional[Decimal] = None
    beneficiary_name: str
    joint_holder_name: Optional[str] = None
    status: FDRStatus
    review_status: DocumentReviewStatus
    source_verification_status: SourceVerificationStatus
    predecessor_fdr_id: Optional[uuid.UUID] = None
    successor_fdr_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FDRListResponse(BaseModel):
    items: List[FDRResponse]
    total: int
    page: int
    page_size: int


class FDRValidationRequest(BaseModel):
    reference_number: str
    bank_name: str
    amount: Decimal = Field(..., gt=0)
    issue_date: date
    maturity_date: date
    institution_id: uuid.UUID
    document_ids: List[uuid.UUID] = []


class FDRValidationResponse(BaseModel):
    outcome: str  # VALID, INVALID, NEEDS_REVIEW
    errors: List[str] = []
    warnings: List[str] = []
    checks: List[Dict[str, Any]] = []
