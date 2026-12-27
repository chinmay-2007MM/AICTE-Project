from datetime import datetime
from typing import Any, Dict, Optional
import uuid
from sqlalchemy import (
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class JobExecutionHistory(Base):
    """
    Persistent audit and execution log for APScheduler background automation tasks.
    Tracks job status, scanned/processed counts, duration, and error diagnostics.
    """
    __tablename__ = "job_execution_history"
    __table_args__ = (
        Index("ix_job_history_job_status", "job_id", "status"),
        Index("ix_job_history_started_at", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    job_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Unique identifier of scheduled job (e.g. check_upcoming_maturities)",
    )
    job_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable job name",
    )
    status: Mapped[str] = mapped_column(
        String(30),
        default="RUNNING",
        nullable=False,
        index=True,
        comment="Execution status (RUNNING, SUCCESS, FAILED, SKIPPED)",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        comment="Job start timestamp",
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Job completion or failure timestamp",
    )
    duration_ms: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Execution duration in milliseconds",
    )
    items_scanned: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Number of items/instruments evaluated",
    )
    items_processed: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Number of items/instruments updated or acted upon",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error diagnostic message if execution failed",
    )
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Structured execution results and payload diagnostics",
    )
    triggered_by: Mapped[str] = mapped_column(
        String(100),
        default="SCHEDULED",
        nullable=False,
        comment="Initiator of execution (SCHEDULED, SYSTEM_ADMIN, or user identifier)",
    )

    def __repr__(self) -> str:
        return f"<JobExecutionHistory(job='{self.job_id}', status='{self.status}', started='{self.started_at}')>"

