from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.models.policy import PolicyCategory, PolicyDecision, PolicyStatus


class RuleCondition(BaseModel):
    """Single condition predicate."""
    field: str = Field(..., description="Field path to evaluate, e.g. 'amount', 'fdr_status', 'bank_name'")
    operator: str = Field(
        ...,
        description="Comparison operator: EQUALS, NOT_EQUALS, GREATER_THAN, GREATER_THAN_OR_EQUAL, LESS_THAN, LESS_THAN_OR_EQUAL, IN, NOT_IN, CONTAINS",
    )
    value: Any = Field(..., description="Target value or array of values to test against")


class RuleItem(BaseModel):
    """Structured rule definition."""
    rule_id: Optional[str] = Field(None, description="Unique rule identifier e.g. 'R1'")
    description: Optional[str] = Field(None, description="Human readable description")
    action: str = Field("DENY", description="Action outcome if rule triggers: DENY, REQUIRE_REVIEW, or ALLOW")
    reason_code: str = Field(..., description="Stable reason code e.g. 'AMOUNT_BELOW_MINIMUM'")
    message: str = Field(..., description="Explanatory message displayed to users")
    logical_operator: str = Field("AND", description="Logical evaluation across conditions: AND or OR")
    conditions: List[RuleCondition] = Field(..., description="List of condition predicates")


class PolicyRulesDefinition(BaseModel):
    """Complete structured rule configuration for a policy."""
    default_decision: str = Field("ALLOW", description="Default decision when no rules trigger: ALLOW or DENY")
    rules: List[RuleItem] = Field(default_factory=list, description="Ordered collection of rule items")


class PolicyCreate(BaseModel):
    """Request payload to create a new draft policy."""
    code: str = Field(..., min_length=3, max_length=64, description="Unique policy identifier code e.g. 'POL-SUB-001'")
    name: str = Field(..., min_length=3, max_length=255, description="Descriptive policy title")
    category: PolicyCategory = Field(..., description="Target lifecycle category")
    description: Optional[str] = Field(None, description="Detailed policy objectives and rationale")
    institution_id: Optional[uuid.UUID] = Field(None, description="Optional tenant scope (None = AICTE Global)")
    is_system: bool = Field(False, description="Flag indicating system baseline policy")
    rules: PolicyRulesDefinition = Field(..., description="Structured condition rules")
    change_summary: Optional[str] = Field("Initial policy draft created", description="Audit note on changes")
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class PolicyUpdate(BaseModel):
    """Request payload to update an existing policy or author a new draft revision."""
    name: Optional[str] = Field(None, min_length=3, max_length=255)
    description: Optional[str] = None
    rules: PolicyRulesDefinition = Field(..., description="Updated structured condition rules")
    change_summary: Optional[str] = Field(None, description="Summary of modifications in this revision")
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class PolicyTestRequest(BaseModel):
    """Payload to test policy rules in sandbox against sample JSON input."""
    version_id: Optional[uuid.UUID] = Field(None, description="Specific version to test (defaults to latest)")
    sample_input: Dict[str, Any] = Field(..., description="Sample context attributes to test against OPA")


class PolicyReviewRequest(BaseModel):
    """Payload for officer approval or rejection."""
    approved: bool = Field(..., description="True to approve, False to reject")
    reason: Optional[str] = Field(None, description="Mandatory reason if rejecting (min 5 chars)")


class PolicyActivateRequest(BaseModel):
    """Payload to activate an approved policy version."""
    version_id: uuid.UUID = Field(..., description="Version to activate")
    reason: Optional[str] = Field(None, description="Optional activation notice")


class PolicyRollbackRequest(BaseModel):
    """Payload to rollback policy to a prior approved version."""
    target_version_number: int = Field(..., ge=1, description="Version number to rollback to")
    reason: str = Field(..., min_length=5, description="Mandatory rollback justification")


class PolicyRetireRequest(BaseModel):
    """Payload to retire an active policy."""
    reason: str = Field(..., min_length=5, description="Mandatory retirement justification")


class PolicyVersionResponse(BaseModel):
    """Details of a specific policy version."""
    id: uuid.UUID
    policy_id: uuid.UUID
    version_number: int
    status: str
    rules: Dict[str, Any]
    rego_code: str
    change_summary: Optional[str] = None
    created_by: uuid.UUID
    creator_name: Optional[str] = None
    approved_by: Optional[uuid.UUID] = None
    approver_name: Optional[str] = None
    activated_by: Optional[uuid.UUID] = None
    activator_name: Optional[str] = None
    rejection_reason: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    test_results: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PolicyResponse(BaseModel):
    """Summary of a policy along with its active version."""
    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    category: str
    status: str
    institution_id: Optional[uuid.UUID] = None
    is_system: bool
    active_version_id: Optional[uuid.UUID] = None
    active_version: Optional[PolicyVersionResponse] = None
    versions_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PolicyListResponse(BaseModel):
    """Paginated list of policies."""
    items: List[PolicyResponse]
    total: int
    page: int
    page_size: int


class PolicyEvaluationLogResponse(BaseModel):
    """Audit record for a policy decision."""
    id: uuid.UUID
    policy_id: Optional[uuid.UUID] = None
    version_number: Optional[int] = None
    category: str
    action: str
    actor_id: Optional[uuid.UUID] = None
    actor_name: Optional[str] = None
    target_type: str
    target_id: Optional[str] = None
    decision: str
    reason_codes: List[str]
    matched_rules: Optional[List[Any]] = None
    input_context: Optional[Dict[str, Any]] = None
    output_details: Optional[Dict[str, Any]] = None
    latency_ms: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OPAHealthResponse(BaseModel):
    """Health and status of Open Policy Agent engine."""
    status: str
    server_url: str
    latency_ms: float
    policies_count: int
    policies: List[str]
    fail_closed: bool
    enabled: bool
