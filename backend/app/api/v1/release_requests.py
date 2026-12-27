from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.fdr import FDRInstrument
from app.models.user import User, UserRole
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus
from app.schemas.workflow import (
    ReleaseCompleteRequest,
    ReleaseDecisionRequest,
    ReleaseRequestCreate,
    ReleaseRequestResponse,
)
from app.services.fdr_service import fdr_lifecycle_service

router = APIRouter(tags=["Release & Refund Workflow"])


@router.post(
    "/fdrs/{fdr_id}/release-requests",
    response_model=ReleaseRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Release / Refund Request",
)
def submit_release_request(
    fdr_id: uuid.UUID,
    req: ReleaseRequestCreate,
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    release_req = fdr_lifecycle_service.submit_release_request(
        db=db,
        fdr=fdr,
        reason=req.reason.strip(),
        applicant=current_user,
    )
    db.commit()
    db.refresh(release_req)
    return release_req


@router.get(
    "/release-requests",
    response_model=List[ReleaseRequestResponse],
    summary="List Release Requests",
)
def list_release_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status_filter: Optional[ReleaseRequestStatus] = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(ReleaseRequest).join(FDRInstrument, ReleaseRequest.fdr_id == FDRInstrument.id)

    # Scoping
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        if not current_user.institution_id:
            return []
        query = query.where(FDRInstrument.institution_id == current_user.institution_id)

    if status_filter:
        query = query.where(ReleaseRequest.status == status_filter)

    query = query.order_by(ReleaseRequest.created_at.desc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


@router.get(
    "/release-requests/{request_id}",
    response_model=ReleaseRequestResponse,
    summary="Get Release Request Details",
)
def get_release_request(
    request_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(ReleaseRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Release request not found.")

    fdr = db.get(FDRInstrument, req.fdr_id)
    if fdr:
        enforce_institution_scope(current_user, fdr.institution_id)
    return req


@router.post(
    "/release-requests/{request_id}/review",
    response_model=ReleaseRequestResponse,
    summary="Assign and Move to Under Review",
)
def move_to_review(
    request_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.APPROVAL_OFFICER, UserRole.VERIFICATION_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    req = db.get(ReleaseRequest, request_id)
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Release request not found.")

    if req.status not in {ReleaseRequestStatus.PENDING, ReleaseRequestStatus.RETURNED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Request is in status {req.status.value}, expected PENDING or RETURNED.",
        )

    req.status = ReleaseRequestStatus.UNDER_REVIEW
    req.reviewer_id = current_user.id
    db.commit()
    db.refresh(req)
    return req


@router.post(
    "/release-requests/{request_id}/decision",
    response_model=ReleaseRequestResponse,
    summary="Record Officer Decision",
    description="Evaluates policy prerequisites and records approval, rejection, or return.",
)
def decide_release_request(
    request_id: uuid.UUID,
    decision_req: ReleaseDecisionRequest,
    current_user: User = Depends(require_roles(UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    updated_req = fdr_lifecycle_service.review_release_request(
        db=db,
        request_id=request_id,
        decision=decision_req.decision,
        reason_text=decision_req.reason_text,
        officer=current_user,
    )
    db.commit()
    db.refresh(updated_req)
    return updated_req


@router.post(
    "/release-requests/{request_id}/complete",
    response_model=ReleaseRequestResponse,
    summary="Complete Release Execution",
    description="Finalizes release with discharge evidence, updating FDR status to RELEASED.",
)
def complete_release_execution(
    request_id: uuid.UUID,
    complete_req: ReleaseCompleteRequest,
    current_user: User = Depends(require_roles(UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    finalized_req = fdr_lifecycle_service.complete_release(
        db=db,
        request_id=request_id,
        discharge_evidence=complete_req.discharge_evidence,
        officer=current_user,
    )
    db.commit()
    db.refresh(finalized_req)
    return finalized_req
