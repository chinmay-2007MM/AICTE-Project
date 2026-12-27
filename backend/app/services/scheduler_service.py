from datetime import date, datetime, timezone
import logging
import os
import time
from typing import Any, Callable, Dict, List, Optional
import uuid
import zlib

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.alert import MaturityAlert
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.institution import Institution
from app.models.notification import NotificationChannel
from app.models.scheduler import JobExecutionHistory
from app.models.user import User, UserRole
from app.services.audit_service import record_audit_event
from app.services.notification_service import notification_service

logger = logging.getLogger("aicte-fdr-portal.scheduler-service")
settings = get_settings()


class SchedulerAutomationService:
    """
    Production background automation and scheduling engine for AICTE FDRPravah.
    Features:
    - Multi-worker coordination using PostgreSQL advisory locks.
    - Idempotent lifecycle transitions and maturity notifications.
    - Persistent execution history and telemetry.
    - Graceful startup, shutdown, and on-demand manual triggers.
    """

    def __init__(self):
        self.scheduler: Optional[BackgroundScheduler] = None
        self.started_at: Optional[datetime] = None
        self._jobs_registry: Dict[str, Dict[str, Any]] = {}
        self._register_job_definitions()

    def _register_job_definitions(self):
        """Registers metadata and target handlers for all background automation jobs."""
        self._jobs_registry = {
            "check_upcoming_maturities": {
                "name": "Upcoming Maturity Compliance Scanner",
                "func": self._job_check_upcoming_maturities,
                "interval_hours": 1,
                "description": "Scans FDRs against [90, 60, 30, 15, 0] day thresholds, advances status, and sends reminders.",
            },
            "process_matured_fdrs": {
                "name": "Maturity-Day Status Auto-Advancement",
                "func": self._job_process_matured_fdrs,
                "interval_hours": 2,
                "description": "Transitions instruments reaching maturity today to MATURED status and dispatches maturity day notices.",
            },
            "process_overdue_fdrs": {
                "name": "Overdue Instrument Sentinel",
                "func": self._job_process_overdue_fdrs,
                "interval_hours": 4,
                "description": "Detects past-maturity unrenewed and unreleased FDRs, logging OVERDUE alerts and warnings.",
            },
            "process_escalations": {
                "name": "Overdue Governance Escalation Dispatcher",
                "func": self._job_process_escalations,
                "interval_hours": 6,
                "description": "Escalates unresolved FDRs overdue by 15+ days to Approval Officers and System Administrators.",
            },
        }

    # ========================================================================
    # Multi-Worker Safety via PostgreSQL Advisory Locks
    # ========================================================================

    @staticmethod
    def _get_lock_key(job_id: str) -> int:
        """Derives a deterministic 32-bit signed positive integer from job_id for advisory locking."""
        return abs(zlib.crc32(job_id.encode("utf-8"))) & 0x7FFFFFFF

    @staticmethod
    def _acquire_lock(db: Session, lock_key: int) -> bool:
        """Attempts to acquire a PostgreSQL advisory lock without blocking."""
        try:
            bind = db.get_bind()
            if bind and bind.dialect.name == "postgresql":
                result = db.execute(
                    text("SELECT pg_try_advisory_lock(:lock_key)"),
                    {"lock_key": lock_key},
                ).scalar()
                return bool(result)
            return True
        except Exception as exc:
            logger.warning(f"Error checking advisory lock for key {lock_key}: {exc}")
            return True

    @staticmethod
    def _release_lock(db: Session, lock_key: int) -> None:
        """Releases the PostgreSQL advisory lock."""
        try:
            bind = db.get_bind()
            if bind and bind.dialect.name == "postgresql":
                db.execute(
                    text("SELECT pg_advisory_unlock(:lock_key)"),
                    {"lock_key": lock_key},
                )
        except Exception as exc:
            logger.warning(f"Error releasing advisory lock for key {lock_key}: {exc}")

    # ========================================================================
    # Job Execution Wrapper with History & Telemetry
    # ========================================================================

    def execute_job(
        self,
        job_id: str,
        triggered_by: str = "SCHEDULED",
        external_db: Optional[Session] = None,
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Executes a registered job with advisory locking, error isolation, execution timing,
        and persistent audit logging.
        """
        job_def = self._jobs_registry.get(job_id)
        if not job_def:
            raise ValueError(f"Job '{job_id}' is not registered.")

        job_name = job_def["name"]
        job_func: Callable = job_def["func"]
        lock_key = self._get_lock_key(job_id)

        # Allocate DB session
        db_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            db_created = True

        start_time = time.perf_counter()
        now = datetime.now(timezone.utc)

        # Try advisory lock
        locked = self._acquire_lock(db, lock_key)
        if not locked:
            logger.info(
                f"[Worker PID {os.getpid()}] Job '{job_id}' skipped: lock acquired by peer worker."
            )
            if db_created:
                db.close()
            return {
                "job_id": job_id,
                "job_name": job_name,
                "status": "SKIPPED",
                "duration_ms": 0,
                "items_scanned": 0,
                "items_processed": 0,
                "details": {"reason": "LOCKED_BY_PEER_WORKER"},
                "message": "Job execution skipped because another worker is actively executing it.",
            }

        history = JobExecutionHistory(
            id=uuid.uuid4(),
            job_id=job_id,
            job_name=job_name,
            status="RUNNING",
            started_at=now,
            triggered_by=triggered_by,
        )
        db.add(history)
        db.commit()

        try:
            # Execute actual job logic
            result = job_func(db=db, reference_date=reference_date)

            duration_ms = int((time.perf_counter() - start_time) * 1000)
            finished_at = datetime.now(timezone.utc)

            history.status = "SUCCESS"
            history.finished_at = finished_at
            history.duration_ms = duration_ms
            history.items_scanned = result.get("items_scanned", 0)
            history.items_processed = result.get("items_processed", 0)
            history.details = result
            history.error_message = None
            db.commit()

            return {
                "job_id": job_id,
                "job_name": job_name,
                "status": "SUCCESS",
                "duration_ms": duration_ms,
                "items_scanned": history.items_scanned,
                "items_processed": history.items_processed,
                "details": result,
                "message": f"Job '{job_name}' completed successfully in {duration_ms}ms.",
            }

        except Exception as exc:
            db.rollback()
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            finished_at = datetime.now(timezone.utc)
            error_str = str(exc)

            logger.error(f"Job '{job_id}' failed: {error_str}", exc_info=True)

            history.status = "FAILED"
            history.finished_at = finished_at
            history.duration_ms = duration_ms
            history.error_message = error_str
            history.details = {"error": error_str}
            db.commit()

            return {
                "job_id": job_id,
                "job_name": job_name,
                "status": "FAILED",
                "duration_ms": duration_ms,
                "items_scanned": history.items_scanned,
                "items_processed": 0,
                "details": {"error": error_str},
                "message": f"Job '{job_name}' failed: {error_str}",
            }

        finally:
            self._release_lock(db, lock_key)
            if db_created:
                db.close()

    # ========================================================================
    # Core Job Logic Implementations
    # ========================================================================

    def _job_check_upcoming_maturities(
        self,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Scans all ACTIVE & EXPIRING FDR instruments across maturity thresholds: [90, 60, 30, 15, 0].
        - Transitions status to EXPIRING (<=30 days) and MATURED (<=0 days).
        - Dispatches idempotent reminders via notification_service.
        """
        today = reference_date or date.today()
        thresholds = sorted(settings.MATURITY_WARNING_DAYS, reverse=True)

        query = (
            select(FDRInstrument)
            .where(FDRInstrument.status.in_([FDRStatus.ACTIVE, FDRStatus.EXPIRING]))
        )
        fdrs = list(db.execute(query).scalars().all())

        created_alerts: List[Dict[str, Any]] = []
        status_transitions: List[Dict[str, Any]] = []
        reminders_dispatched: int = 0

        for fdr in fdrs:
            days_to_maturity = (fdr.maturity_date - today).days

            # 1. Status auto-transitions
            if days_to_maturity <= 0 and fdr.status != FDRStatus.MATURED:
                fdr.status = FDRStatus.MATURED
                status_transitions.append({
                    "fdr_id": str(fdr.id),
                    "reference": fdr.reference_number,
                    "new_status": "MATURED",
                    "days": days_to_maturity,
                })
            elif 0 < days_to_maturity <= 30 and fdr.status == FDRStatus.ACTIVE:
                fdr.status = FDRStatus.EXPIRING
                status_transitions.append({
                    "fdr_id": str(fdr.id),
                    "reference": fdr.reference_number,
                    "new_status": "EXPIRING",
                    "days": days_to_maturity,
                })

            # 2. Determine applicable threshold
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
                # Idempotency check against existing MaturityAlert
                existing_check = select(MaturityAlert).where(
                    MaturityAlert.fdr_id == fdr.id,
                    MaturityAlert.alert_type == applicable_alert_type,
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
                    created_alerts.append({
                        "fdr_id": str(fdr.id),
                        "alert_type": applicable_alert_type,
                        "days_remaining": days_to_maturity,
                    })

                    # Dispatch persistent, idempotent notifications
                    dispatched = notification_service.create_maturity_reminders_for_fdr(
                        db=db,
                        fdr=fdr,
                        threshold_days=applicable_threshold or 0,
                    )
                    reminders_dispatched += len(dispatched)

        db.flush()

        if created_alerts or status_transitions:
            record_audit_event(
                db=db,
                action="SCHEDULER_MATURITY_SCAN_COMPLETED",
                target_type="system",
                target_id="apscheduler",
                event_metadata={
                    "reference_date": today.isoformat(),
                    "scanned_count": len(fdrs),
                    "alerts_created": len(created_alerts),
                    "status_transitions": len(status_transitions),
                    "reminders_dispatched": reminders_dispatched,
                },
            )

        return {
            "reference_date": today.isoformat(),
            "items_scanned": len(fdrs),
            "items_processed": len(created_alerts) + len(status_transitions),
            "alerts_created": len(created_alerts),
            "status_transitions": status_transitions,
            "reminders_dispatched": reminders_dispatched,
        }

    def _job_process_matured_fdrs(
        self,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Specifically targets instruments reaching maturity on or before reference_date
        that are still flagged as ACTIVE or EXPIRING.
        """
        today = reference_date or date.today()

        query = (
            select(FDRInstrument)
            .where(
                FDRInstrument.status.in_([FDRStatus.ACTIVE, FDRStatus.EXPIRING]),
                FDRInstrument.maturity_date <= today,
            )
        )
        fdrs = list(db.execute(query).scalars().all())
        matured_ids: List[str] = []

        for fdr in fdrs:
            fdr.status = FDRStatus.MATURED
            matured_ids.append(str(fdr.id))

            # Idempotently add MATURED alert
            existing = db.execute(
                select(MaturityAlert).where(
                    MaturityAlert.fdr_id == fdr.id,
                    MaturityAlert.alert_type == "MATURED",
                )
            ).scalars().first()

            if not existing:
                db.add(MaturityAlert(
                    id=uuid.uuid4(),
                    fdr_id=fdr.id,
                    alert_type="MATURED",
                    due_date=fdr.maturity_date,
                    threshold_days=0,
                    status="PENDING",
                ))
                notification_service.create_maturity_reminders_for_fdr(
                    db=db,
                    fdr=fdr,
                    threshold_days=0,
                )

        db.flush()

        if matured_ids:
            record_audit_event(
                db=db,
                action="SCHEDULER_MATURED_FDRS_PROCESSED",
                target_type="system",
                target_id="apscheduler",
                event_metadata={
                    "count": len(matured_ids),
                    "fdr_ids": matured_ids,
                },
            )

        return {
            "reference_date": today.isoformat(),
            "items_scanned": len(fdrs),
            "items_processed": len(matured_ids),
            "matured_fdr_ids": matured_ids,
        }

    def _job_process_overdue_fdrs(
        self,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Identifies FDRs past their maturity date that remain unresolved
        (not renewed, not released, not closed).
        """
        today = reference_date or date.today()

        query = (
            select(FDRInstrument)
            .where(
                FDRInstrument.status == FDRStatus.MATURED,
                FDRInstrument.maturity_date < today,
            )
        )
        fdrs = list(db.execute(query).scalars().all())
        overdue_alerts: List[str] = []

        for fdr in fdrs:
            existing = db.execute(
                select(MaturityAlert).where(
                    MaturityAlert.fdr_id == fdr.id,
                    MaturityAlert.alert_type == "OVERDUE",
                )
            ).scalars().first()

            if not existing:
                db.add(MaturityAlert(
                    id=uuid.uuid4(),
                    fdr_id=fdr.id,
                    alert_type="OVERDUE",
                    due_date=fdr.maturity_date,
                    threshold_days=0,
                    status="PENDING",
                ))
                notification_service.create_maturity_reminders_for_fdr(
                    db=db,
                    fdr=fdr,
                    threshold_days=-1,
                )
                overdue_alerts.append(str(fdr.id))

        db.flush()
        return {
            "items_scanned": len(fdrs),
            "items_processed": len(overdue_alerts),
            "overdue_fdr_ids": overdue_alerts,
        }

    def _job_process_escalations(
        self,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Escalates FDRs overdue by 15+ days to Approval Officers and System Administrators.
        """
        today = reference_date or date.today()

        query = (
            select(FDRInstrument)
            .where(
                FDRInstrument.status == FDRStatus.MATURED,
                FDRInstrument.maturity_date < today,
            )
        )
        fdrs = list(db.execute(query).scalars().all())
        escalated_ids: List[str] = []

        # Find AICTE officers for escalation
        officers = list(
            db.execute(
                select(User).where(
                    User.role.in_([UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value]),
                    User.is_active == True,
                )
            ).scalars().all()
        )

        for fdr in fdrs:
            days_overdue = (today - fdr.maturity_date).days
            if days_overdue >= 15:
                escalation_alert_type = "ESCALATION_OVERDUE_15D"
                existing = db.execute(
                    select(MaturityAlert).where(
                        MaturityAlert.fdr_id == fdr.id,
                        MaturityAlert.alert_type == escalation_alert_type,
                    )
                ).scalars().first()

                if not existing:
                    db.add(MaturityAlert(
                        id=uuid.uuid4(),
                        fdr_id=fdr.id,
                        alert_type=escalation_alert_type,
                        due_date=fdr.maturity_date,
                        threshold_days=-days_overdue,
                        status="ESCALATED",
                    ))
                    escalated_ids.append(str(fdr.id))

                    # Dispatch official Email & SMS escalation notices to the respective institution
                    notification_service.create_maturity_reminders_for_fdr(
                        db=db,
                        fdr=fdr,
                        threshold_days=-days_overdue,
                    )

                    # Dispatch notification to AICTE officers
                    for officer in officers:
                        if officer.email:
                            esc_notif = notification_service.enqueue_notification(
                                db=db,
                                recipient=officer.email,
                                channel=NotificationChannel.EMAIL,
                                event_type=escalation_alert_type,
                                subject=f"URGENT ESCALATION: Unresolved FDR {fdr.fdr_number} overdue by {days_overdue} days",
                                body=(
                                    f"Attention Compliance Officer,\n\n"
                                    f"FDR {fdr.fdr_number} (Ref: {fdr.reference_number}, Bank: {fdr.bank_name}) "
                                    f"for amount ₹{fdr.principal_amount:,.2f} is overdue by {days_overdue} days "
                                    f"without renewal or release request.\n"
                                    f"Immediate administrative review is required.\n\n"
                                    f"Portal Automated Compliance Sentinel"
                                ),
                                fdr_id=fdr.id,
                                institution_id=fdr.institution_id,
                                idempotency_key=f"esc-{fdr.id}-{officer.id}",
                            )
                            notification_service.dispatch_notification(db=db, notification_id=esc_notif.id)

        db.flush()
        return {
            "items_scanned": len(fdrs),
            "items_processed": len(escalated_ids),
            "escalated_fdr_ids": escalated_ids,
        }

    # ========================================================================
    # Lifecycle Management
    # ========================================================================

    def start(self):
        """Starts the background scheduler service."""
        if self.scheduler and self.scheduler.running:
            logger.info("APScheduler already active.")
            return

        self.scheduler = BackgroundScheduler(timezone=timezone.utc, daemon=True)

        # Register jobs
        for job_id, defn in self._jobs_registry.items():
            self.scheduler.add_job(
                func=self.execute_job,
                kwargs={"job_id": job_id, "triggered_by": "SCHEDULED"},
                trigger=IntervalTrigger(hours=defn["interval_hours"], timezone=timezone.utc),
                id=job_id,
                name=defn["name"],
                replace_existing=True,
                max_instances=1,
                coalesce=True,
            )

        self.scheduler.start()
        self.started_at = datetime.now(timezone.utc)
        logger.info(
            f"APScheduler background engine started successfully with {len(self._jobs_registry)} jobs registered."
        )

    def shutdown(self):
        """Gracefully shuts down the background scheduler."""
        if self.scheduler and self.scheduler.running:
            logger.info("Shutting down APScheduler...")
            self.scheduler.shutdown(wait=False)
            self.scheduler = None
            self.started_at = None
            logger.info("APScheduler shutdown completed.")

    def get_status(self) -> Dict[str, Any]:
        """Returns current scheduler operational health and runtime metadata."""
        is_running = bool(self.scheduler and self.scheduler.running)
        return {
            "running": is_running,
            "state": "RUNNING" if is_running else "STOPPED",
            "timezone": "UTC",
            "active_jobs_count": len(self.scheduler.get_jobs()) if is_running else len(self._jobs_registry),
            "worker_pid": os.getpid(),
            "started_at": self.started_at,
            "scheduler_type": "APScheduler BackgroundScheduler",
        }

    def list_jobs(self, db: Session) -> List[Dict[str, Any]]:
        """Returns registered jobs with runtime trigger and latest execution status."""
        results: List[Dict[str, Any]] = []

        for job_id, defn in self._jobs_registry.items():
            next_run = None
            if self.scheduler and self.scheduler.running:
                job_inst = self.scheduler.get_job(job_id)
                if job_inst:
                    next_run = getattr(job_inst, "next_run_time", None)

            # Query latest execution history from database
            latest_hist = (
                db.execute(
                    select(JobExecutionHistory)
                    .where(JobExecutionHistory.job_id == job_id)
                    .order_by(desc(JobExecutionHistory.started_at))
                    .limit(1)
                )
                .scalars()
                .first()
            )

            results.append({
                "job_id": job_id,
                "name": defn["name"],
                "trigger": f"Interval: every {defn['interval_hours']} hours",
                "next_run_time": next_run,
                "last_status": latest_hist.status if latest_hist else None,
                "last_run_time": latest_hist.started_at if latest_hist else None,
                "last_duration_ms": latest_hist.duration_ms if latest_hist else None,
            })

        return results


scheduler_service = SchedulerAutomationService()

