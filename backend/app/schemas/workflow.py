from datetime import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.models.workflow import ReleaseRequestStatus


class ReleaseRequestCreate(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500, description="Justification for FDR release / refund")


class ReleaseDecisionRequest(BaseModel):
    decision: str = Field(..., description="Decision: APPROVED, REJECTED, or RETURNED")
    reason_text: str = Field(..., min_length=5, max_length=500, description="Mandatory reason explaining decision")


class ReleaseCompleteRequest(BaseModel):
    discharge_evidence: str = Field(..., min_length=5, max_length=500, description="Simulated or real discharge reference/evidence")


class ReleaseRequestResponse(BaseModel):
    id: uuid.UUID
    fdr_id: uuid.UUID
    requested_by: uuid.UUID
    reason: str
    status: ReleaseRequestStatus
    reviewer_id: Optional[uuid.UUID] = None
    review_notes: Optional[str] = None
    decision_reason: Optional[str] = None
    decision_at: Optional[datetime] = None
    policy_check_results: Optional[Dict[str, Any]] = None
    discharge_evidence: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RenewalRequest(BaseModel):
    successor_fdr_id: uuid.UUID = Field(..., description="ID of newly registered successor FDR instrument")
    reason: str = Field(..., min_length=5, max_length=500, description="Reason for renewal / replacement")


class RenewalResponse(BaseModel):
    id: uuid.UUID
    prior_fdr_id: uuid.UUID
    successor_fdr_id: uuid.UUID
    reason: str
    created_by: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
