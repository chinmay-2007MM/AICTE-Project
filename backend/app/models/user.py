import enum
import uuid
from typing import TYPE_CHECKING, Optional
from sqlalchemy import Boolean, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.institution import Institution


class UserRole(str, enum.Enum):
    """
    Standard stakeholder roles aligned with the AICTE FDR Blueprint:
    - INSTITUTION_STAFF: Submits and manages drafts/documents for their institution.
    - VERIFICATION_OFFICER: Inspects OCR extraction, verifies details, routes discrepancies.
    - APPROVAL_OFFICER: Evaluates release/refund requests, approves/rejects within policy.
    - SYSTEM_ADMIN: Configures system, manages users and institutions.
    - AUDITOR: Read-only inspector of records, decisions, timelines, and audit trails.
    """
    INSTITUTION_STAFF = "INSTITUTION_STAFF"
    VERIFICATION_OFFICER = "VERIFICATION_OFFICER"
    APPROVAL_OFFICER = "APPROVAL_OFFICER"
    SYSTEM_ADMIN = "SYSTEM_ADMIN"
    AUDITOR = "AUDITOR"


class User(Base, TimestampMixin):
    """
    User entity representing stakeholders across institutions and AICTE administration.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    institution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Associated institution for institutional staff; NULL for AICTE central officers",
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
        comment="Unique user email address",
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="",
        comment="Bcrypt or Argon2 secure password hash",
    )
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Full display name of the user",
    )
    role: Mapped[str] = mapped_column(
        String(50),
        default=UserRole.INSTITUTION_STAFF.value,
        nullable=False,
        comment="System role (INSTITUTION_STAFF, VERIFICATION_OFFICER, APPROVAL_OFFICER, SYSTEM_ADMIN, AUDITOR)",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Flag indicating active account status",
    )

    # Relationships
    institution: Mapped[Optional["Institution"]] = relationship(
        back_populates="users",
    )

    def __repr__(self) -> str:
        return f"<User(email='{self.email}', role='{self.role}')>"
