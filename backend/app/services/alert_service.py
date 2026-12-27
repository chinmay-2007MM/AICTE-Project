from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.alert import MaturityAlert
from app.models.fdr import FDRInstrument, FDRStatus
from app.services.audit_service import record_audit_event

settings = get_settings()


class MaturityAlertService:
    """
    Service scanning FDR instruments against maturity thresholds and generating alerts idempotently.
    """

    def scan_and_generate_alerts(self, db: Session, reference_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Scans all active and expiring FDR instruments against maturity thresholds.
        Ensures idempotency via (fdr_id, alert_type) uniqueness.
        """
        today = reference_date or date.today()
        thresholds = sorted(settings.MATURITY_WARNING_DAYS, reverse=True)

        query = (
            select(FDRInstrument)
            .where(FDRInstrument.status.in_([FDRStatus.ACTIVE, FDRStatus.EXPIRING]))
        )
        fdrs = list(db.execute(query).scalars().all())

        created_alerts: List[MaturityAlert] = []
        status_updates: List[Dict[str, Any]] = []

        for fdr in fdrs:
            days_to_maturity = (fdr.maturity_date - today).days

            # Lifecycle status auto-advancement
            if days_to_maturity <= 0 and fdr.status != FDRStatus.MATURED:
                fdr.status = FDRStatus.MATURED
                status_updates.append({"fdr_id": str(fdr.id), "new_status": "MATURED", "days": days_to_maturity})
            elif 0 < days_to_maturity <= 30 and fdr.status == FDRStatus.ACTIVE:
                fdr.status = FDRStatus.EXPIRING
                status_updates.append({"fdr_id": str(fdr.id), "new_status": "EXPIRING", "days": days_to_maturity})

            # Determine applicable alert type
            applicable_alert_type = None
            applicable_threshold = None

            if days_to_maturity < 0:
                applicable_alert_type = "OVERDUE"
                applicable_threshold = 0
            elif days_to_maturity == 0:
                applicable_alert_type = "MATURED"
                applicable_threshold = 0
            else:
                for t in sorted(thresholds):
                    if t > 0 and days_to_maturity <= t:
                        applicable_alert_type = f"MATURITY_IN_{t}_DAYS"
                        applicable_threshold = t
                        break

            if applicable_alert_type:
                # Idempotency check: see if alert already generated
                existing_check = (
                    select(MaturityAlert)
                    .where(
                        MaturityAlert.fdr_id == fdr.id,
                        MaturityAlert.alert_type == applicable_alert_type,
                    )
                )
                existing = db.execute(existing_check).scalars().first()
                if not existing:
                    alert = MaturityAlert(
                        id=uuid.uuid4(),
                        fdr_id=fdr.id,
                        alert_type=applicable_alert_type,
                        due_date=fdr.maturity_date,
                        threshold_days=applicable_threshold or 0,
                        status="PENDING",
                    )
                    db.add(alert)
                    created_alerts.append(alert)

                    # Enqueue reliable maturity reminder notifications (Phase 7)
                    from app.services.notification_service import notification_service
                    notification_service.create_maturity_reminders_for_fdr(
                        db=db,
                        fdr=fdr,
                        threshold_days=applicable_threshold or 0,
                    )

        db.flush()

        if created_alerts or status_updates:
            record_audit_event(
                db=db,
                action="MATURITY_MONITORING_JOB_EXECUTED",
                target_type="system",
                target_id="scheduler",
                event_metadata={
                    "reference_date": today.isoformat(),
                    "scanned_count": len(fdrs),
                    "alerts_created": len(created_alerts),
                    "status_updates": len(status_updates),
                },
            )

        return {
            "reference_date": today.isoformat(),
            "scanned_instruments_count": len(fdrs),
            "new_alerts_created_count": len(created_alerts),
            "status_transitions_count": len(status_updates),
            "created_alert_types": [a.alert_type for a in created_alerts],
        }


alert_service = MaturityAlertService()
