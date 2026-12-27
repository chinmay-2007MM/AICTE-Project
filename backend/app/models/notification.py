from datetime import datetime
import enum
from typing import TYPE_CHECKING, Any, Dict, Optional
import uuid
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.fdr import FDRInstrument
    from app.models.institution import Institution


class NotificationChannel(str, enum.Enum):
    EMAIL = "EMAIL"
    SMS = "SMS"


class NotificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    SENDING = "SENDING"
    ATTEMPTED = "ATTEMPTED"
    ACCEPTED_BY_GMAIL = "ACCEPTED_BY_GMAIL"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    SIMULATED = "SIMULATED"


class Notification(Base):
    """
    Persistent notification delivery record for operational and maturity alerts.
    Enforces idempotency, bounded retries, and delivery state tracking.
    """
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_notification_idempotency_key"),
        Index("ix_notifications_status_next_retry", "status", "next_retry_at"),
        Index("ix_notifications_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    fdr_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Associated FDR instrument if applicable",
    )
    institution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Scoped institution for tenant isolation",
    )
    recipient: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Normalized recipient destination (email address or phone number)",
    )
    sender_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Authorized sender email address used for dispatch (e.g. administrator Gmail)",
    )
    channel: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
        comment="Delivery channel (EMAIL or SMS)",
    )
    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Business event type (e.g. MATURITY_REMINDER_30_DAYS, DISCREPANCY_ALERT)",
    )
    subject: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Email subject or SMS summary header",
    )
    body: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Plain text message body (sanitized and masked for SMS)",
    )
    html_body: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="MIME HTML message body for email delivery",
    )
    template_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
        comment="Template identifier used to format notification",
    )
    template_version: Mapped[Optional[str]] = mapped_column(
        String(20),
        default="v1.0",
        nullable=True,
        comment="Version tag of the rendered template",
    )
    status: Mapped[str] = mapped_column(
        String(30),
        default=NotificationStatus.PENDING.value,
        nullable=False,
        index=True,
        comment="Delivery lifecycle state (PENDING, QUEUED, SENDING, ATTEMPTED, ACCEPTED_BY_GMAIL, DELIVERED, FAILED, SIMULATED)",
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Current number of delivery attempts made",
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer,
        default=3,
        nullable=False,
        comment="Maximum allowed retry attempts before permanent failure",
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="Deterministic idempotency token preventing duplicate delivery",
    )
    provider_type: Mapped[str] = mapped_column(
        String(50),
        default="MOCK",
        nullable=False,
        comment="Active provider connector used for dispatch",
    )
    provider_reference: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="External gateway transaction or message ID",
    )
    error_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Standardized error code upon delivery failure",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Sanitized diagnostic failure reason",
    )
    sanitized_response: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Sanitized gateway response metadata with secrets stripped",
    )
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when next retry attempt becomes eligible",
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of successful delivery or simulation",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    fdr: Mapped[Optional["FDRInstrument"]] = relationship(
        foreign_keys=[fdr_id],
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        foreign_keys=[institution_id],
    )

    def __repr__(self) -> str:
        return (
            f"<Notification(id='{self.id}', channel='{self.channel}', "
            f"event='{self.event_type}', status='{self.status}', attempts={self.attempt_count})>"
        )
