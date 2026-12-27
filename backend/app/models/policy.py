import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.institution import Institution
    from app.models.user import User


class PolicyCategory(str, enum.Enum):
    """Supported categories for policy enforcement points."""
    FDR_SUBMISSION = "FDR_SUBMISSION"
    DOCUMENT_SCRUTINY = "DOCUMENT_SCRUTINY"
    BANK_VERIFICATION = "BANK_VERIFICATION"
    RELEASE_APPROVAL = "RELEASE_APPROVAL"
    FINANCIAL_THRESHOLD = "FINANCIAL_THRESHOLD"


class PolicyStatus(str, enum.Enum):
    """Lifecycle statuses for policies and individual policy versions."""
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    RETIRED = "RETIRED"


class PolicyDecision(str, enum.Enum):
    """Evaluation outcomes returned by the policy engine."""
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_REVIEW = "REQUIRE_REVIEW"
    ERROR = "ERROR"


class Policy(Base, TimestampMixin):
    """
    Policy entity representing an authorization or validation rule set.
    Can be system-wide (AICTE global) or institution-scoped.
    """
    __tablename__ = "policies"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    code: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=PolicyStatus.DRAFT.value,
        nullable=False,
        index=True,
    )
    institution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    is_system: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    active_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("policy_versions.id", use_alter=True, name="fk_policy_active_version"),
        nullable=True,
    )

    # Relationships
    versions: Mapped[List["PolicyVersion"]] = relationship(
        "PolicyVersion",
        back_populates="policy",
        foreign_keys="[PolicyVersion.policy_id]",
        cascade="all, delete-orphan",
        order_by="PolicyVersion.version_number.desc()",
    )
    active_version: Mapped[Optional["PolicyVersion"]] = relationship(
        "PolicyVersion",
        foreign_keys=[active_version_id],
        post_update=True,
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution",
        lazy="joined",
    )


class PolicyVersion(Base, TimestampMixin):
    """
    Immutable version of a policy containing structured rules and compiled Rego code.
    Enforces separation of duties (author cannot approve) and audit tracking.
    """
    __tablename__ = "policy_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("policies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default=PolicyStatus.DRAFT.value,
        nullable=False,
        index=True,
    )
    rules: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
    )
    rego_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    change_summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=False,
    )
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=True,
    )
    activated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=True,
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    effective_from: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    effective_to: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    test_results: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
    )

    # Relationships
    policy: Mapped["Policy"] = relationship(
        "Policy",
        back_populates="versions",
        foreign_keys=[policy_id],
    )
    creator: Mapped["User"] = relationship(
        "User",
        foreign_keys=[created_by],
        lazy="joined",
    )
    approver: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[approved_by],
        lazy="joined",
    )
    activator: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[activated_by],
        lazy="joined",
    )

    __table_args__ = (
        UniqueConstraint("policy_id", "version_number", name="uq_policy_version_number"),
    )


class PolicyEvaluationLog(Base):
    """
    Immutable audit trail of policy evaluations executed against OPA.
    Preserves decision, reason codes, execution latency, and sanitized context.
    """
    __tablename__ = "policy_evaluation_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    version_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    target_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    decision: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )
    reason_codes: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )
    matched_rules: Mapped[Optional[List[Any]]] = mapped_column(
        JSON,
        nullable=True,
    )
    input_context: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
    )
    output_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
    )
    latency_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    actor: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[actor_id],
        lazy="joined",
    )
    policy: Mapped[Optional["Policy"]] = relationship(
        "Policy",
        foreign_keys=[policy_id],
        lazy="joined",
    )
