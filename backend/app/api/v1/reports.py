from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.schemas.report import InventoryReportResponse, MaturityReportResponse
from app.services.report_service import report_service

router = APIRouter(prefix="/reports", tags=["Reporting & Analytics"])


@router.get(
    "/inventory",
    response_model=InventoryReportResponse,
    summary="FDR Inventory & Status Distribution",
)
def get_inventory_report(
    institution_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_inst_id = current_user.institution_id if current_user.role == UserRole.INSTITUTION_STAFF.value else institution_id
    data = report_service.get_inventory_summary(db=db, institution_id=target_inst_id)
    return InventoryReportResponse(
        total_instruments=data["total_instruments"],
        total_principal_inr=data["total_principal_inr"],
        currency=data["currency"],
        distribution=data["distribution"],
        generated_at=data["generated_at"],
    )


@router.get(
    "/maturities",
    response_model=MaturityReportResponse,
    summary="Maturity Monitoring Queue",
)
def get_maturity_report(
    days_ahead: int = Query(90, ge=1, le=365),
    institution_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_inst_id = current_user.institution_id if current_user.role == UserRole.INSTITUTION_STAFF.value else institution_id
    data = report_service.get_maturity_queue(db=db, institution_id=target_inst_id, days_ahead=days_ahead)
    return MaturityReportResponse(
        reference_date=data["reference_date"],
        overdue_count=data["overdue_count"],
        upcoming_count=data["upcoming_count"],
        overdue_instruments=data["overdue_instruments"],
        upcoming_instruments=data["upcoming_instruments"],
    )


@router.get(
    "/export/fdrs.csv",
    summary="Export FDR Records to CSV",
    description="Streams a sanitized CSV file of FDR inventory with CSV formula injection protection.",
)
def export_fdrs_csv(
    institution_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_inst_id = current_user.institution_id if current_user.role == UserRole.INSTITUTION_STAFF.value else institution_id
    csv_data = report_service.export_fdrs_csv(db=db, institution_id=target_inst_id)

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="aicte_fdr_inventory_export.csv"'},
    )
