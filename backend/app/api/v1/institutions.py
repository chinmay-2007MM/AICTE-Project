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
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.schemas.institution import (
    InstitutionCreate,
    InstitutionResponse,
    InstitutionUpdate,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/institutions", tags=["Institutions"])


@router.post(
    "",
    response_model=InstitutionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Institution (Admin Only)",
)
def create_institution(
    req: InstitutionCreate,
    current_user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    code_normalized = req.institution_code.strip()
    existing = db.execute(select(Institution).where(Institution.institution_code == code_normalized)).scalars().first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Institution with code '{code_normalized}' already exists.",
        )

    inst = Institution(
        id=uuid.uuid4(),
        institution_code=code_normalized,
        institution_name=req.institution_name.strip(),
        address=req.address,
        state=req.state,
        contact_email=str(req.contact_email) if req.contact_email else None,
        contact_phone=req.contact_phone,
        accounts_officer_email=str(req.accounts_officer_email) if req.accounts_officer_email else None,
        principal_email=str(req.principal_email) if req.principal_email else None,
        email_notification_enabled=req.email_notification_enabled,
        sms_notification_enabled=req.sms_notification_enabled,
        contact_verification_status=req.contact_verification_status,
        is_active=req.is_active,
    )
    db.add(inst)
    db.flush()

    record_audit_event(
        db=db,
        action="INSTITUTION_CREATED",
        target_type="institution",
        target_id=str(inst.id),
        actor=current_user,
        event_metadata={"institution_code": inst.institution_code, "name": inst.institution_name},
    )
    db.commit()
    db.refresh(inst)
    return inst


@router.get(
    "",
    response_model=List[InstitutionResponse],
    summary="List Institutions",
)
def list_institutions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Institution)

    # Scoping: Institutional staff only sees their assigned institution
    if current_user.role == UserRole.INSTITUTION_STAFF.value:
        if not current_user.institution_id:
            return []
        query = query.where(Institution.id == current_user.institution_id)
    else:
        if is_active is not None:
            query = query.where(Institution.is_active == is_active)
        if search:
            query = query.where(
                Institution.institution_name.ilike(f"%{search.strip()}%")
                | Institution.institution_code.ilike(f"%{search.strip()}%")
            )

    query = query.order_by(Institution.institution_name.asc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


@router.get(
    "/{institution_id}",
    response_model=InstitutionResponse,
    summary="Get Institution Details",
)
def get_institution(
    institution_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_institution_scope(current_user, institution_id)
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")
    return inst


@router.patch(
    "/{institution_id}",
    response_model=InstitutionResponse,
    summary="Update Institution (Admin Only)",
)
def update_institution(
    institution_id: uuid.UUID,
    req: InstitutionUpdate,
    current_user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    update_data = req.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(inst, field, val)

    record_audit_event(
        db=db,
        action="INSTITUTION_UPDATED",
        target_type="institution",
        target_id=str(inst.id),
        actor=current_user,
        event_metadata=update_data,
    )
    db.commit()
    db.refresh(inst)
    return inst
