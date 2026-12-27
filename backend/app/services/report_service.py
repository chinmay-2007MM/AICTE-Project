import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.fdr import FDRInstrument, FDRStatus
from app.models.institution import Institution
from app.models.user import User
from app.models.verification import Discrepancy, DiscrepancyStatus
from app.models.workflow import ReleaseRequest


def sanitize_csv_cell(value: Any) -> str:
    """
    Sanitizes values to prevent CSV formula injection attacks (CWE-1236).
    Prepends a single quote if string value begins with =, +, -, @, \\t, \\r, or |.
    Preserves legitimate numeric types (Decimal, int, float) without quoting.
    """
    if value is None:
        return ""
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    str_val = str(value)
    if str_val and str_val[0] in ("=", "+", "-", "@", "\t", "\r", "|"):
        return f"'{str_val}"
    return str_val


class ReportService:
    """
    Service generating operational dashboards, analytics summaries, and secure CSV exports.
    """

    def get_inventory_summary(
        self,
        db: Session,
        institution_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        """Returns FDR inventory count and total principal sum categorized by lifecycle status."""
        query = select(
            FDRInstrument.status,
            func.count(FDRInstrument.id).label("count"),
            func.sum(FDRInstrument.principal_amount).label("total_principal"),
        )
        if institution_id:
            query = query.where(FDRInstrument.institution_id == institution_id)
        query = query.group_by(FDRInstrument.status)

        results = db.execute(query).all()

        by_status = {}
        total_count = 0
        total_amount = Decimal("0.00")

        for r_status, count, total_amt in results:
            val = Decimal(str(total_amt or 0))
            by_status[r_status.value] = {
                "count": count,
                "total_principal": str(val),
            }
            total_count += count
            total_amount += val

        return {
            "total_instruments": total_count,
            "total_principal_inr": str(total_amount),
            "currency": "INR",
            "distribution": by_status,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def get_maturity_queue(
        self,
        db: Session,
        institution_id: Optional[uuid.UUID] = None,
        days_ahead: int = 90,
    ) -> Dict[str, Any]:
        """Surfaces upcoming and overdue FDR instruments within specified time window."""
        today = date.today()
        horizon_date = today + timedelta(days=days_ahead)
        query = (
            select(FDRInstrument)
            .where(
                FDRInstrument.status.in_([FDRStatus.ACTIVE, FDRStatus.EXPIRING, FDRStatus.MATURED]),
                FDRInstrument.maturity_date <= horizon_date,
            )
            .order_by(FDRInstrument.maturity_date.asc())
        )
        if institution_id:
            query = query.where(FDRInstrument.institution_id == institution_id)

        fdrs = list(db.execute(query).scalars().all())

        overdue = []
        upcoming = []

        for fdr in fdrs:
            days = (fdr.maturity_date - today).days
            item = {
                "id": str(fdr.id),
                "reference_number": fdr.reference_number,
                "fdr_number": fdr.fdr_number,
                "bank_name": fdr.bank_name,
                "principal_amount": str(fdr.principal_amount),
                "maturity_date": fdr.maturity_date.isoformat(),
                "days_remaining": days,
                "status": fdr.status.value,
            }
            if days <= 0:
                overdue.append(item)
            else:
                upcoming.append(item)

        return {
            "reference_date": today.isoformat(),
            "overdue_count": len(overdue),
            "upcoming_count": len(upcoming),
            "overdue_instruments": overdue,
            "upcoming_instruments": upcoming,
        }

    def export_fdrs_csv(
        self,
        db: Session,
        institution_id: Optional[uuid.UUID] = None,
    ) -> str:
        """
        Exports FDR inventory to CSV format with formula injection sanitization.
        """
        query = (
            select(FDRInstrument, Institution.institution_code, Institution.institution_name)
            .join(Institution, FDRInstrument.institution_id == Institution.id)
            .order_by(FDRInstrument.created_at.desc())
        )
        if institution_id:
            query = query.where(FDRInstrument.institution_id == institution_id)

        records = db.execute(query).all()

        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

        # Header row
        writer.writerow([
            "Reference Number",
            "Institution Code",
            "Institution Name",
            "Bank Name",
            "Branch Name",
            "IFSC Code",
            "FDR Number",
            "Principal Amount (INR)",
            "Issue Date",
            "Maturity Date",
            "Interest Rate (%)",
            "Lifecycle Status",
            "Review Status",
            "Source Verification Status",
        ])

        for fdr, inst_code, inst_name in records:
            writer.writerow([
                sanitize_csv_cell(fdr.reference_number),
                sanitize_csv_cell(inst_code),
                sanitize_csv_cell(inst_name),
                sanitize_csv_cell(fdr.bank_name),
                sanitize_csv_cell(fdr.branch_name or "N/A"),
                sanitize_csv_cell(fdr.ifsc_code or "N/A"),
                sanitize_csv_cell(fdr.fdr_number),
                sanitize_csv_cell(str(fdr.principal_amount)),
                sanitize_csv_cell(fdr.issue_date.isoformat()),
                sanitize_csv_cell(fdr.maturity_date.isoformat()),
                sanitize_csv_cell(str(fdr.interest_rate) if fdr.interest_rate else "N/A"),
                sanitize_csv_cell(fdr.status.value),
                sanitize_csv_cell(fdr.review_status.value),
                sanitize_csv_cell(fdr.source_verification_status.value),
            ])

        return output.getvalue()


report_service = ReportService()
