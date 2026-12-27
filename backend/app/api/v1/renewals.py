from typing import Any, Dict, List
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.fdr import FDRInstrument
from app.models.user import User, UserRole
from app.schemas.workflow import RenewalRequest, RenewalResponse
from app.services.fdr_service import fdr_lifecycle_service

router = APIRouter(prefix="/fdrs", tags=["Renewal & Replacement Lineage"])


@router.post(
    "/{prior_fdr_id}/renew",
    response_model=RenewalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Link Renewal / Replacement FDR",
    description="Connects prior FDR to successor instrument, marking prior as REPLACED and preserving history.",
)
def renew_fdr(
    prior_fdr_id: uuid.UUID,
    req: RenewalRequest,
    current_user: User = Depends(require_roles(UserRole.INSTITUTION_STAFF, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    prior_fdr = db.get(FDRInstrument, prior_fdr_id)
    if not prior_fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prior FDR instrument not found.")
    enforce_institution_scope(current_user, prior_fdr.institution_id)

    successor_fdr = db.get(FDRInstrument, req.successor_fdr_id)
    if not successor_fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Successor FDR instrument not found.")
    enforce_institution_scope(current_user, successor_fdr.institution_id)

    if prior_fdr.institution_id != successor_fdr.institution_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot link renewal between instruments of different institutions.",
        )

    link = fdr_lifecycle_service.process_renewal_replacement(
        db=db,
        prior_fdr=prior_fdr,
        successor_fdr=successor_fdr,
        reason=req.reason.strip(),
        actor=current_user,
    )
    db.commit()
    db.refresh(link)
    return link


@router.get(
    "/{fdr_id}/lineage",
    summary="Get FDR Renewal Lineage Chain",
)
def get_fdr_lineage(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    # Trace backward to find origin
    predecessors: List[Dict[str, Any]] = []
    curr = fdr
    visited = {fdr.id}
    while curr.predecessor_fdr_id:
        pred = db.get(FDRInstrument, curr.predecessor_fdr_id)
        if not pred or pred.id in visited:
            break
        visited.add(pred.id)
        predecessors.append({
            "id": str(pred.id),
            "reference_number": pred.reference_number,
            "fdr_number": pred.fdr_number,
            "bank_name": pred.bank_name,
            "principal_amount": str(pred.principal_amount),
            "maturity_date": pred.maturity_date.isoformat(),
            "status": pred.status.value,
        })
        curr = pred

    # Trace forward to find latest successor
    successors: List[Dict[str, Any]] = []
    curr = fdr
    while curr.successor_fdr_id:
        succ = db.get(FDRInstrument, curr.successor_fdr_id)
        if not succ or succ.id in visited:
            break
        visited.add(succ.id)
        successors.append({
            "id": str(succ.id),
            "reference_number": succ.reference_number,
            "fdr_number": succ.fdr_number,
            "bank_name": succ.bank_name,
            "principal_amount": str(succ.principal_amount),
            "maturity_date": succ.maturity_date.isoformat(),
            "status": succ.status.value,
        })
        curr = succ

    return {
        "current_fdr": {
            "id": str(fdr.id),
            "reference_number": fdr.reference_number,
            "fdr_number": fdr.fdr_number,
            "status": fdr.status.value,
        },
        "predecessors": list(reversed(predecessors)),
        "successors": successors,
    }
