import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, Optional
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.fdr import FDRInstrument
    from app.models.user import User


class ReleaseRequestStatus(str, enum.Enum):
    """
    Status of an FDR release/refund request:
    PENDING -> UNDER_REVIEW -> RETURNED -> RESUBMITTED, or REJECTED, or APPROVED -> COMPLETED
    """
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    RETURNED = "RETURNED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    COMPLETED = "COMPLETED"


class ReleaseRequest(Base, TimestampMixin):
    """
    Formal release / refund request submitted by an institution and reviewed by AICTE officers.
    Separates request approval from actual bank discharge evidence.
    """
    __tablename__ = "release_requests"
    __table_args__ = (
        Index("ix_release_fdr_status", "fdr_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    fdr_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="FDR instrument requested for release",
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Institution user who submitted the release request",
    )
    reason: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Justification for release (e.g. Course closure, Moratorium completion)",
    )
    status: Mapped[ReleaseRequestStatus] = mapped_column(
        Enum(ReleaseRequestStatus, name="release_status_enum", native_enum=False),
        default=ReleaseRequestStatus.PENDING,
        nullable=False,
        index=True,
        comment="Release workflow state",
    )
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="Assigned officer reviewing the request",
    )
    review_notes: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Officer review notes or instructions",
    )
    decision_reason: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Mandatory reason explaining approval, rejection, or return",
    )
    decision_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when the decision was finalized",
    )
    policy_check_results: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Policy evaluation results (e.g. OPA reason codes, prerequisite checks)",
    )
    discharge_evidence: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Simulated or real discharge reference/evidence recorded upon COMPLETED",
    )

    # Relationships
    fdr: Mapped["FDRInstrument"] = relationship(
        back_populates="release_requests",
    )
    applicant: Mapped["User"] = relationship(
        foreign_keys=[requested_by],
    )
    reviewer: Mapped[Optional["User"]] = relationship(
        foreign_keys=[reviewer_id],
    )

    def __repr__(self) -> str:
        return f"<ReleaseRequest(fdr='{self.fdr_id}', status='{self.status.value}')>"


class RenewalLink(Base):
    """
    Explicit successor-predecessor link connecting renewed or replaced FDR instruments.
    Preserves audit history and lineage without mutating prior financial records.
    """
    __tablename__ = "renewal_links"
    __table_args__ = (
        UniqueConstraint("prior_fdr_id", name="uq_renewal_prior_fdr"),
        UniqueConstraint("successor_fdr_id", name="uq_renewal_successor_fdr"),
        CheckConstraint("prior_fdr_id != successor_fdr_id", name="ck_renewal_no_self_link"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    prior_fdr_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Original / predecessor FDR instrument",
    )
    successor_fdr_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Replacement / successor FDR instrument",
    )
    reason: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Reason for replacement/renewal (e.g. Bank rate renewal, deposit extension)",
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<RenewalLink(prior='{self.prior_fdr_id}' -> succ='{self.successor_fdr_id}')>"
