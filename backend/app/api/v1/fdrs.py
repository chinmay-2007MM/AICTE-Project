from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    enforce_institution_scope,
    get_current_user,
    require_roles,
)
from app.models.fdr import DocumentReviewStatus, FDRInstrument, FDRStatus, SourceVerificationStatus
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.schemas.fdr import (
    FDRCreate,
    FDRListResponse,
    FDRResponse,
    FDRUpdate,
    FDRValidationRequest,
    FDRValidationResponse,
)
from app.services.audit_service import record_audit_event
from app.services.fdr_service import fdr_lifecycle_service
from app.services.policy_service import policy_service
from app.models.policy import PolicyCategory

router = APIRouter(prefix="/fdrs", tags=["FDR Registry & Lifecycle"])


@router.post(
    "/validate",
    response_model=FDRValidationResponse,
    summary="Validate FDR Submission",
    description="Pre-submission validation endpoint evaluating completeness, duplicate rules, and date logic.",
)
def validate_fdr(
    req: FDRValidationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_institution_scope(current_user, req.institution_id)
    """
    Blueprint-compliant validation service implementing:
    - Date ordering checks (maturity_date >= issue_date)
    - Positive amount checks
    - Duplicate detection for (bank_name, reference/instrument number)
    - Document evidence checklist
    """
    errors: List[str] = []
    warnings: List[str] = []
    checks: List[dict] = []

    # 1. Date Order Check
    if req.maturity_date < req.issue_date:
        errors.append("Maturity date must be on or after issue date.")
        checks.append({"code": "DATE_ORDER", "result": "FAIL", "message": "Maturity before issue date."})
    else:
        checks.append({"code": "DATE_ORDER", "result": "PASS", "message": "Maturity date is valid."})

    # 2. Positive Amount Check
    if req.amount <= 0:
        errors.append("Principal amount must be strictly greater than zero.")
        checks.append({"code": "POSITIVE_AMOUNT", "result": "FAIL"})
    else:
        checks.append({"code": "POSITIVE_AMOUNT", "result": "PASS"})

    # 3. Duplicate Detection Check
    dup_query = (
        select(FDRInstrument)
        .where(
            func.lower(FDRInstrument.bank_name) == req.bank_name.strip().lower(),
            func.lower(FDRInstrument.fdr_number) == req.reference_number.strip().lower(),
        )
    )
    dup = db.execute(dup_query).scalars().first()
    if dup:
        errors.append(f"An instrument with number '{req.reference_number}' already exists for bank '{req.bank_name}'.")
        checks.append({"code": "DUPLICATE_CHECK", "result": "FAIL", "message": "Duplicate bank instrument."})
    else:
        checks.append({"code": "DUPLICATE_CHECK", "result": "PASS"})

    # 4. Document Evidence Check
    if not req.document_ids:
        warnings.append("No supporting document evidence linked. Officer review will require attached PDF receipt.")
        checks.append({"code": "DOCUMENT_CHECKLIST", "result": "WARNING", "message": "Supporting evidence missing."})
    else:
        checks.append({"code": "DOCUMENT_CHECKLIST", "result": "PASS"})

    # 5. Dynamic OPA Policy Enforcement for FDR_SUBMISSION
    opa_val_input = {
        "amount": float(req.amount),
        "bank_name": req.bank_name.strip(),
        "institution_id": str(req.institution_id),
        "document_count": len(req.document_ids),
        "issue_date": str(req.issue_date),
        "maturity_date": str(req.maturity_date),
        "actor_role": current_user.role,
    }
    opa_val_res = policy_service.evaluate_workflow_policy(
        category=PolicyCategory.FDR_SUBMISSION,
        action="validate_fdr",
        input_data=opa_val_input,
        db=db,
        actor=current_user,
        target_type="fdr_validation",
        institution_id=req.institution_id,
    )
    if not opa_val_res["allowed"]:
        for code in opa_val_res["reason_codes"]:
            errors.append(f"Policy rejection: {code}")
            checks.append({"code": "OPA_POLICY_CHECK", "result": "FAIL", "message": code})
    elif opa_val_res.get("decision") == "require_review":
        for code in opa_val_res["reason_codes"]:
            warnings.append(f"Policy review required: {code}")
            checks.append({"code": "OPA_POLICY_CHECK", "result": "WARNING", "message": code})
    else:
        checks.append({"code": "OPA_POLICY_CHECK", "result": "PASS", "message": "All active policies passed."})

    outcome = "INVALID" if errors else ("NEEDS_REVIEW" if warnings else "VALID")

    return FDRValidationResponse(
        outcome=outcome,
        errors=errors,
        warnings=warnings,
        checks=checks,
    )


@router.post(
    "",
    response_model=FDRResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register New FDR Instrument",
)
def create_fdr(
    req: FDRCreate,
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    enforce_institution_scope(current_user, req.institution_id)

    # Verify institution exists and is active
    inst = db.get(Institution, req.institution_id)
    if not inst or not inst.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target institution does not exist or is inactive.",
        )

    # Check reference number uniqueness
    ref_norm = req.reference_number.strip()
    if db.execute(select(FDRInstrument).where(FDRInstrument.reference_number == ref_norm)).scalars().first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"FDR with reference number '{ref_norm}' already exists.",
        )

    # Check composite uniqueness rule (bank_name + fdr_number)
    bank_norm = req.bank_name.strip()
    fdr_no_norm = req.fdr_number.strip()
    dup_fdr = db.execute(
        select(FDRInstrument).where(
            FDRInstrument.bank_name == bank_norm,
            FDRInstrument.fdr_number == fdr_no_norm,
        )
    ).scalars().first()
    if dup_fdr:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An FDR with number '{fdr_no_norm}' from bank '{bank_norm}' is already registered.",
        )

    # Evaluate dynamic OPA policy for FDR_SUBMISSION before persisting
    opa_create_input = {
        "amount": float(req.principal_amount),
        "bank_name": bank_norm,
        "institution_id": str(req.institution_id),
        "beneficiary_name": req.beneficiary_name.strip(),
        "actor_role": current_user.role,
    }
    opa_create_eval = policy_service.evaluate_workflow_policy(
        category=PolicyCategory.FDR_SUBMISSION,
        action="create_fdr",
        input_data=opa_create_input,
        db=db,
        actor=current_user,
        target_type="fdr_instrument",
        institution_id=req.institution_id,
    )
    if not opa_create_eval["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "FDR registration blocked by active policy.",
                "reason_codes": opa_create_eval["reason_codes"],
                "decision": opa_create_eval["decision"],
                "details": opa_create_eval.get("details", {}),
            },
        )

    fdr = FDRInstrument(
        id=uuid.uuid4(),
        reference_number=ref_norm,
        institution_id=req.institution_id,
        bank_name=bank_norm,
        branch_name=req.branch_name.strip() if req.branch_name else None,
        branch_code=req.branch_code.strip() if req.branch_code else None,
        ifsc_code=req.ifsc_code.strip() if req.ifsc_code else None,
        fdr_number=fdr_no_norm,
        principal_amount=req.principal_amount,
        currency=req.currency,
        issue_date=req.issue_date,
        maturity_date=req.maturity_date,
        interest_rate=req.interest_rate,
        beneficiary_name=req.beneficiary_name.strip(),
        joint_holder_name=req.joint_holder_name.strip() if req.joint_holder_name else None,
        status=FDRStatus.DRAFT,
        review_status=DocumentReviewStatus.NOT_REVIEWED,
        source_verification_status=SourceVerificationStatus.NOT_CHECKED,
    )
    db.add(fdr)
    db.flush()

    record_audit_event(
        db=db,
        action="FDR_CREATED",
        target_type="fdr_instrument",
        target_id=str(fdr.id),
        actor=current_user,
        event_metadata={
            "reference_number": fdr.reference_number,
            "bank_name": fdr.bank_name,
            "principal_amount": str(fdr.principal_amount),
        },
    )
    db.commit()
    db.refresh(fdr)
    return fdr


@router.get(
    "",
    response_model=FDRListResponse,
    summary="List and Filter FDR Instruments",
)
def list_fdrs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=500),
    page: Optional[int] = Query(None, ge=1),
    page_size: Optional[int] = Query(None, ge=1, le=500),
    status_filter: Optional[FDRStatus] = Query(None, alias="status"),
    bank_name: Optional[str] = None,
    institution_id: Optional[uuid.UUID] = None,
    matures_before: Optional[date] = None,
    matures_after: Optional[date] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if page_size is not None:
        limit = page_size
    if page is not None:
        skip = (page - 1) * limit

    query = select(FDRInstrument)

    # Scoping
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        if not current_user.institution_id:
            return FDRListResponse(items=[], total=0, page=1, page_size=limit)
        query = query.where(FDRInstrument.institution_id == current_user.institution_id)
    elif institution_id:
        query = query.where(FDRInstrument.institution_id == institution_id)

    # Filters
    if status_filter:
        query = query.where(FDRInstrument.status == status_filter)
    if bank_name:
        query = query.where(FDRInstrument.bank_name.ilike(f"%{bank_name.strip()}%"))
    if matures_before:
        query = query.where(FDRInstrument.maturity_date <= matures_before)
    if matures_after:
        query = query.where(FDRInstrument.maturity_date >= matures_after)
    if search:
        query = query.where(
            FDRInstrument.reference_number.ilike(f"%{search.strip()}%")
            | FDRInstrument.fdr_number.ilike(f"%{search.strip()}%")
            | FDRInstrument.bank_name.ilike(f"%{search.strip()}%")
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = db.execute(count_query).scalar_one()

    # Pagination & sorting
    query = query.order_by(FDRInstrument.created_at.desc()).offset(skip).limit(limit)
    items = list(db.execute(query).scalars().all())

    page = (skip // limit) + 1
    return FDRListResponse(items=items, total=total, page=page, page_size=limit)


@router.get(
    "/{fdr_id}",
    response_model=FDRResponse,
    summary="Get FDR Instrument Details",
)
def get_fdr(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)
    return fdr


@router.patch(
    "/{fdr_id}",
    response_model=FDRResponse,
    summary="Update Permitted Fields (Draft Only)",
    description="Updates editable metadata. Prohibited on active, approved, or released instruments.",
)
def update_fdr(
    fdr_id: uuid.UUID,
    req: FDRUpdate,
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    if fdr.status != FDRStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"FDR in status {fdr.status.value} cannot be edited directly. Only DRAFT instruments permit field edits.",
        )

    update_dict = req.model_dump(exclude_unset=True)
    prev_state = {k: getattr(fdr, k) for k in update_dict}

    for k, v in update_dict.items():
        setattr(fdr, k, v)

    record_audit_event(
        db=db,
        action="FDR_METADATA_UPDATED",
        target_type="fdr_instrument",
        target_id=str(fdr.id),
        actor=current_user,
        previous_state=prev_state,
        new_state=update_dict,
    )
    db.commit()
    db.refresh(fdr)
    return fdr


@router.post(
    "/{fdr_id}/submit",
    response_model=FDRResponse,
    summary="Submit FDR for Verification",
    description="Transitions instrument from DRAFT to SUBMITTED.",
)
def submit_fdr(
    fdr_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    # Evaluate dynamic OPA policy for FDR_SUBMISSION before submission
    opa_submit_input = {
        "amount": float(fdr.principal_amount),
        "bank_name": fdr.bank_name,
        "institution_id": str(fdr.institution_id),
        "fdr_status": fdr.status.value,
        "document_count": len(fdr.documents),
        "actor_role": current_user.role,
    }
    opa_sub_eval = policy_service.evaluate_workflow_policy(
        category=PolicyCategory.FDR_SUBMISSION,
        action="submit_fdr",
        input_data=opa_submit_input,
        db=db,
        actor=current_user,
        target_type="fdr_instrument",
        target_id=str(fdr.id),
        institution_id=fdr.institution_id,
    )
    if not opa_sub_eval["allowed"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "FDR submission blocked by active policy.",
                "reason_codes": opa_sub_eval["reason_codes"],
                "decision": opa_sub_eval["decision"],
                "details": opa_sub_eval.get("details", {}),
            },
        )

    updated_fdr = fdr_lifecycle_service.transition_fdr_status(
        db=db,
        fdr=fdr,
        new_status=FDRStatus.SUBMITTED,
        actor=current_user,
        reason="Submitted by institution staff for verification",
    )
    db.commit()
    db.refresh(updated_fdr)
    return updated_fdr


@router.post(
    "/{fdr_id}/activate",
    response_model=FDRResponse,
    summary="Activate FDR (Officer Only)",
    description="Transitions instrument from SUBMITTED to ACTIVE upon successful verification.",
)
def activate_fdr(
    fdr_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.VERIFICATION_OFFICER, UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")

    updated_fdr = fdr_lifecycle_service.transition_fdr_status(
        db=db,
        fdr=fdr,
        new_status=FDRStatus.ACTIVE,
        actor=current_user,
        reason="Approved and activated by reviewing officer",
    )
    db.commit()
    db.refresh(updated_fdr)
    return updated_fdr
