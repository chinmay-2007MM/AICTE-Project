from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.models.verification import DiscrepancyStatus


class VerificationSimulateRequest(BaseModel):
    scenario: str = Field("MATCH", description="Simulation scenario: MATCH, MISMATCH, EXPIRED, UNAVAILABLE, TIMEOUT, RATE_LIMITED, SCHEMA_ERROR")


class VerificationExecuteRequest(BaseModel):
    provider_override: Optional[str] = Field(
        None,
        description="Provider override: PRISM (Stoplight Prism Mock), SIMULATED, SANDBOX, HTTP_REST",
    )
    scenario: Optional[str] = Field(
        None,
        description="Simulation scenario: MATCH, MISMATCH_AMOUNT, MISMATCH_IDENTIFIER, MISMATCH_DATE, EXPIRED, UNSUPPORTED_FIELDS, NOT_FOUND, UNAVAILABLE, RATE_LIMITED, TIMEOUT",
    )


class FieldComparisonItem(BaseModel):
    field: str
    submitted_value: Any
    bank_value: Any
    status: str = Field("MATCH", description="MATCH, MISMATCH, or UNSUPPORTED")
    message: Optional[str] = None


class VerificationResponse(BaseModel):
    request_id: str
    mode: str = "SIMULATED"
    provider: Optional[str] = "Prism-Bank-API-Mock"
    banner: Optional[str] = None
    result: str
    fdr_id: str
    checked_at: str
    is_confirmed: bool = False
    status_code: int = 200
    error_code: Optional[str] = None
    cbs_reference_id: Optional[str] = None
    field_comparisons: List[Dict[str, Any]] = Field(default_factory=list)
    discrepancy_fields: List[str] = Field(default_factory=list)
    unsupported_fields: List[str] = Field(default_factory=list)
    opa_decision: Optional[str] = None
    opa_reason_codes: List[str] = Field(default_factory=list)
    summary: Dict[str, Any]


class VerificationScenarioItem(BaseModel):
    scenario_id: str
    name: str
    description: str
    expected_status_code: int
    expected_outcome: str
    prefer_header: str


class ProviderStatusResponse(BaseModel):
    provider_type: str
    mode: str
    status: str
    is_live: bool = False
    supported_banks: List[str]
    sandbox_available: bool = False
    prism_service: Optional[Dict[str, Any]] = None
    integration_prerequisites: List[str]
    details: Dict[str, Any] = Field(default_factory=dict)


class DiscrepancyResponse(BaseModel):
    id: uuid.UUID
    fdr_id: uuid.UUID
    field_name: str
    submitted_value: str
    extracted_value: str
    severity: str
    status: DiscrepancyStatus
    resolution_note: Optional[str] = None
    resolved_by: Optional[uuid.UUID] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DiscrepancyResolveRequest(BaseModel):
    action: str = Field(..., description="'RESOLVE' or 'WAIVE'")
    resolution_note: str = Field(..., min_length=5, description="Mandatory reason explaining discrepancy resolution or waiver")
