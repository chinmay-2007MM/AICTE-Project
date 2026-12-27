from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.policy import (
    Policy,
    PolicyCategory,
    PolicyEvaluationLog,
    PolicyStatus,
    PolicyVersion,
)
from app.models.user import User, UserRole
from app.schemas.policy import (
    OPAHealthResponse,
    PolicyActivateRequest,
    PolicyCreate,
    PolicyEvaluationLogResponse,
    PolicyListResponse,
    PolicyResponse,
    PolicyReviewRequest,
    PolicyRollbackRequest,
    PolicyRetireRequest,
    PolicyTestRequest,
    PolicyUpdate,
    PolicyVersionResponse,
)
from app.services.opa_client import opa_client
from app.services.policy_service import policy_service

router = APIRouter(prefix="/policies", tags=["Open Policy Agent & Policy Management"])


@router.get(
    "/health",
    response_model=OPAHealthResponse,
    summary="Check OPA Engine Health & Integration Status",
)
def get_opa_health(
    current_user: User = Depends(get_current_user),
):
    """Returns live status of the Open Policy Agent Docker service and loaded packages."""
    health = opa_client.check_health()
    return OPAHealthResponse(
        status=health.get("status", "unknown"),
        server_url=health.get("server_url", opa_client.server_url),
        latency_ms=health.get("latency_ms", 0.0),
        policies_count=health.get("policies_count", 0),
        policies=health.get("policies", []),
        fail_closed=health.get("fail_closed", True),
        enabled=health.get("enabled", True),
    )


@router.get(
    "",
    response_model=PolicyListResponse,
    summary="List & Filter Policies",
)
def list_policies(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    category: Optional[PolicyCategory] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    institution_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns list of policies with active version and version count.
    Enforces tenant isolation: Institution staff only see global policies or their own institution's policies.
    """
    query = select(Policy)

    # Tenant scoping
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        query = query.where(
            or_(
                Policy.institution_id == current_user.institution_id,
                Policy.institution_id.is_(None),
            )
        )
    elif institution_id:
        query = query.where(Policy.institution_id == institution_id)

    if category:
        query = query.where(Policy.category == category.value)

    if status_filter:
        query = query.where(Policy.status == status_filter.upper())

    if search:
        query = query.where(
            Policy.code.ilike(f"%{search.strip()}%")
            | Policy.name.ilike(f"%{search.strip()}%")
            | Policy.description.ilike(f"%{search.strip()}%")
        )

    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total = db.execute(count_query).scalar_one()

    # Pagination
    items_query = query.order_by(Policy.created_at.desc()).offset(skip).limit(limit)
    policies = list(db.execute(items_query).scalars().all())

    # Build response with version counts
    result_items: List[PolicyResponse] = []
    for p in policies:
        v_count = db.execute(
            select(func.count(PolicyVersion.id)).where(PolicyVersion.policy_id == p.id)
        ).scalar_one()

        active_v_resp = None
        if p.active_version:
            av = p.active_version
            active_v_resp = PolicyVersionResponse(
                id=av.id,
                policy_id=av.policy_id,
                version_number=av.version_number,
                status=av.status,
                rules=av.rules,
                rego_code=av.rego_code,
                change_summary=av.change_summary,
                created_by=av.created_by,
                creator_name=av.creator.full_name if av.creator else None,
                approved_by=av.approved_by,
                approver_name=av.approver.full_name if av.approver else None,
                activated_by=av.activated_by,
                activator_name=av.activator.full_name if av.activator else None,
                rejection_reason=av.rejection_reason,
                effective_from=av.effective_from,
                effective_to=av.effective_to,
                test_results=av.test_results,
                created_at=av.created_at,
                updated_at=av.updated_at,
            )

        result_items.append(
            PolicyResponse(
                id=p.id,
                code=p.code,
                name=p.name,
                description=p.description,
                category=p.category,
                status=p.status,
                institution_id=p.institution_id,
                is_system=p.is_system,
                active_version_id=p.active_version_id,
                active_version=active_v_resp,
                versions_count=v_count,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
        )

    page = (skip // limit) + 1
    return PolicyListResponse(items=result_items, total=total, page=page, page_size=limit)


@router.post(
    "",
    response_model=PolicyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create New Policy Draft",
)
def create_policy(
    req: PolicyCreate,
    current_user: User = Depends(
        require_roles(
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """Creates a new policy and initial draft version (v1) with compiled Rego code."""
    data = req.model_dump()
    data["category"] = req.category.value
    data["rules"] = req.rules.model_dump()

    policy = policy_service.create_policy_draft(
        db=db,
        actor=current_user,
        data=data,
    )
    return PolicyResponse(
        id=policy.id,
        code=policy.code,
        name=policy.name,
        description=policy.description,
        category=policy.category,
        status=policy.status,
        institution_id=policy.institution_id,
        is_system=policy.is_system,
        active_version_id=policy.active_version_id,
        active_version=None,
        versions_count=1,
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


@router.get(
    "/{policy_id}",
    response_model=PolicyResponse,
    summary="Get Policy Details",
)
def get_policy(
    policy_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetches policy details along with its current active version."""
    policy = db.get(Policy, policy_id)
    if not policy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

    v_count = db.execute(
        select(func.count(PolicyVersion.id)).where(PolicyVersion.policy_id == policy.id)
    ).scalar_one()

    active_v_resp = None
    if policy.active_version:
        av = policy.active_version
        active_v_resp = PolicyVersionResponse(
            id=av.id,
            policy_id=av.policy_id,
            version_number=av.version_number,
            status=av.status,
            rules=av.rules,
            rego_code=av.rego_code,
            change_summary=av.change_summary,
            created_by=av.created_by,
            creator_name=av.creator.full_name if av.creator else None,
            approved_by=av.approved_by,
            approver_name=av.approver.full_name if av.approver else None,
            activated_by=av.activated_by,
            activator_name=av.activator.full_name if av.activator else None,
            rejection_reason=av.rejection_reason,
            effective_from=av.effective_from,
            effective_to=av.effective_to,
            test_results=av.test_results,
            created_at=av.created_at,
            updated_at=av.updated_at,
        )

    return PolicyResponse(
        id=policy.id,
        code=policy.code,
        name=policy.name,
        description=policy.description,
        category=policy.category,
        status=policy.status,
        institution_id=policy.institution_id,
        is_system=policy.is_system,
        active_version_id=policy.active_version_id,
        active_version=active_v_resp,
        versions_count=v_count,
        created_at=policy.created_at,
        updated_at=policy.updated_at,
    )


@router.get(
    "/{policy_id}/versions",
    response_model=List[PolicyVersionResponse],
    summary="List All Policy Versions",
)
def list_policy_versions(
    policy_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns chronological audit history of all versions for a policy."""
    policy = db.get(Policy, policy_id)
    if not policy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

    versions = list(
        db.execute(
            select(PolicyVersion)
            .where(PolicyVersion.policy_id == policy.id)
            .order_by(PolicyVersion.version_number.desc())
        )
        .scalars()
        .all()
    )

    results: List[PolicyVersionResponse] = []
    for v in versions:
        results.append(
            PolicyVersionResponse(
                id=v.id,
                policy_id=v.policy_id,
                version_number=v.version_number,
                status=v.status,
                rules=v.rules,
                rego_code=v.rego_code,
                change_summary=v.change_summary,
                created_by=v.created_by,
                creator_name=v.creator.full_name if v.creator else None,
                approved_by=v.approved_by,
                approver_name=v.approver.full_name if v.approver else None,
                activated_by=v.activated_by,
                activator_name=v.activator.full_name if v.activator else None,
                rejection_reason=v.rejection_reason,
                effective_from=v.effective_from,
                effective_to=v.effective_to,
                test_results=v.test_results,
                created_at=v.created_at,
                updated_at=v.updated_at,
            )
        )
    return results


@router.put(
    "/{policy_id}",
    response_model=PolicyVersionResponse,
    summary="Update Draft or Author Next Revision",
)
def update_policy(
    policy_id: uuid.UUID,
    req: PolicyUpdate,
    current_user: User = Depends(
        require_roles(
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """Updates the current draft or authors a new version if policy is already approved/active."""
    data = req.model_dump(exclude_unset=True)
    if "rules" in data:
        data["rules"] = req.rules.model_dump()

    target_version = policy_service.update_policy_draft(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        data=data,
    )
    return PolicyVersionResponse(
        id=target_version.id,
        policy_id=target_version.policy_id,
        version_number=target_version.version_number,
        status=target_version.status,
        rules=target_version.rules,
        rego_code=target_version.rego_code,
        change_summary=target_version.change_summary,
        created_by=target_version.created_by,
        creator_name=target_version.creator.full_name if target_version.creator else None,
        approved_by=target_version.approved_by,
        approver_name=target_version.approver.full_name if target_version.approver else None,
        activated_by=target_version.activated_by,
        activator_name=target_version.activator.full_name if target_version.activator else None,
        rejection_reason=target_version.rejection_reason,
        effective_from=target_version.effective_from,
        effective_to=target_version.effective_to,
        test_results=target_version.test_results,
        created_at=target_version.created_at,
        updated_at=target_version.updated_at,
    )


@router.post(
    "/{policy_id}/test",
    summary="Dry-Run Test Policy Against OPA",
)
def test_policy_sandbox(
    policy_id: uuid.UUID,
    req: PolicyTestRequest,
    current_user: User = Depends(
        require_roles(
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """
    Executes a real OPA dry run using an isolated sandbox policy module.
    Evaluates sample_input and verifies outcome without mutating active production rules.
    """
    return policy_service.test_policy(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        version_id=req.version_id,
        sample_input=req.sample_input,
    )


@router.post(
    "/{policy_id}/submit",
    response_model=PolicyVersionResponse,
    summary="Submit Draft for Officer Approval",
)
def submit_policy_version(
    policy_id: uuid.UUID,
    version_id: uuid.UUID = Query(..., description="Version ID to submit"),
    current_user: User = Depends(
        require_roles(
            UserRole.VERIFICATION_OFFICER,
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """Submits a DRAFT or VALIDATED policy version for formal approval."""
    v = policy_service.submit_policy_for_approval(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        version_id=version_id,
    )
    return PolicyVersionResponse(
        id=v.id,
        policy_id=v.policy_id,
        version_number=v.version_number,
        status=v.status,
        rules=v.rules,
        rego_code=v.rego_code,
        change_summary=v.change_summary,
        created_by=v.created_by,
        creator_name=v.creator.full_name if v.creator else None,
        approved_by=v.approved_by,
        approver_name=v.approver.full_name if v.approver else None,
        activated_by=v.activated_by,
        activator_name=v.activator.full_name if v.activator else None,
        rejection_reason=v.rejection_reason,
        effective_from=v.effective_from,
        effective_to=v.effective_to,
        test_results=v.test_results,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


@router.post(
    "/{policy_id}/review",
    response_model=PolicyVersionResponse,
    summary="Approve or Reject Policy Version (Separation of Duties Enforced)",
)
def review_policy(
    policy_id: uuid.UUID,
    version_id: uuid.UUID = Query(..., description="Version ID to approve or reject"),
    req: PolicyReviewRequest = ...,
    current_user: User = Depends(
        require_roles(
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """
    Approves or rejects a submitted version.
    Strictly enforces Separation of Duties: Policy author CANNOT approve their own submission.
    """
    v = policy_service.review_policy_version(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        version_id=version_id,
        approved=req.approved,
        reason=req.reason,
    )
    return PolicyVersionResponse(
        id=v.id,
        policy_id=v.policy_id,
        version_number=v.version_number,
        status=v.status,
        rules=v.rules,
        rego_code=v.rego_code,
        change_summary=v.change_summary,
        created_by=v.created_by,
        creator_name=v.creator.full_name if v.creator else None,
        approved_by=v.approved_by,
        approver_name=v.approver.full_name if v.approver else None,
        activated_by=v.activated_by,
        activator_name=v.activator.full_name if v.activator else None,
        rejection_reason=v.rejection_reason,
        effective_from=v.effective_from,
        effective_to=v.effective_to,
        test_results=v.test_results,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


@router.post(
    "/{policy_id}/activate",
    response_model=PolicyResponse,
    summary="Activate Approved Policy in Live OPA",
)
def activate_policy(
    policy_id: uuid.UUID,
    req: PolicyActivateRequest,
    current_user: User = Depends(
        require_roles(
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """
    Activates an approved version and pushes the compiled Rego module into OPA.
    Marks prior active version as SUPERSEDED.
    """
    pol = policy_service.activate_policy_version(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        version_id=req.version_id,
        reason=req.reason,
    )
    return get_policy(policy_id=pol.id, current_user=current_user, db=db)


@router.post(
    "/{policy_id}/rollback",
    response_model=PolicyResponse,
    summary="Rollback Policy to Prior Approved Version",
)
def rollback_policy(
    policy_id: uuid.UUID,
    req: PolicyRollbackRequest,
    current_user: User = Depends(
        require_roles(
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """Performs controlled rollback to a prior approved version with mandatory justification."""
    pol = policy_service.rollback_policy(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        target_version_number=req.target_version_number,
        reason=req.reason,
    )
    return get_policy(policy_id=pol.id, current_user=current_user, db=db)


@router.post(
    "/{policy_id}/retire",
    response_model=PolicyResponse,
    summary="Retire Policy & Remove from OPA",
)
def retire_policy(
    policy_id: uuid.UUID,
    req: PolicyRetireRequest,
    current_user: User = Depends(
        require_roles(
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
):
    """Retires policy and cleans up module from OPA engine."""
    pol = policy_service.retire_policy(
        db=db,
        actor=current_user,
        policy_id=policy_id,
        reason=req.reason,
    )
    return get_policy(policy_id=pol.id, current_user=current_user, db=db)


@router.get(
    "/evaluations/logs",
    response_model=List[PolicyEvaluationLogResponse],
    summary="List Policy Evaluation Audit Logs",
)
def list_evaluation_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category: Optional[str] = None,
    decision: Optional[str] = None,
    target_id: Optional[str] = None,
    current_user: User = Depends(
        require_roles(
            UserRole.APPROVAL_OFFICER,
            UserRole.SYSTEM_ADMIN,
            UserRole.AUDITOR,
        )
    ),
    db: Session = Depends(get_db),
):
    """Returns immutable audit trail of real OPA evaluations and decisions."""
    query = select(PolicyEvaluationLog)
    if category:
        query = query.where(PolicyEvaluationLog.category == category.upper())
    if decision:
        query = query.where(PolicyEvaluationLog.decision == decision.upper())
    if target_id:
        query = query.where(PolicyEvaluationLog.target_id == target_id)

    query = query.order_by(PolicyEvaluationLog.created_at.desc()).offset(skip).limit(limit)
    logs = list(db.execute(query).scalars().all())

    results: List[PolicyEvaluationLogResponse] = []
    for log in logs:
        results.append(
            PolicyEvaluationLogResponse(
                id=log.id,
                policy_id=log.policy_id,
                version_number=log.version_number,
                category=log.category,
                action=log.action,
                actor_id=log.actor_id,
                actor_name=log.actor.full_name if log.actor else None,
                target_type=log.target_type,
                target_id=log.target_id,
                decision=log.decision,
                reason_codes=log.reason_codes,
                matched_rules=log.matched_rules,
                input_context=log.input_context,
                output_details=log.output_details,
                latency_ms=log.latency_ms,
                created_at=log.created_at,
            )
        )
    return results
