import uuid
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.fdr import FDRInstrument


class Institution(Base, TimestampMixin):
    """
    Educational Institution entity registered with AICTE.

    Uniqueness rule:
    Each institution is uniquely identified by `institution_code` (e.g. AICTE Permanent Institute ID).
    Codes are stored as trimmed strings with a database-level unique constraint and index.
    """
    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    institution_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
        comment="Unique AICTE Permanent Institute ID / Code",
    )
    institution_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Official registered name of the institution",
    )
    address: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    state: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    contact_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Official registered contact email address",
    )
    contact_phone: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Official registered mobile / contact phone number",
    )
    accounts_officer_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Official Accounts Officer email address for financial and FDR notices",
    )
    principal_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Principal / Director official institutional email address",
    )
    email_notification_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Master toggle enabling/disabling automated email notifications for this college",
    )
    sms_notification_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Toggle enabling/disabling SMS notifications for this college",
    )
    contact_verification_status: Mapped[str] = mapped_column(
        String(30),
        default="VERIFIED",
        nullable=False,
        comment="Contact verification state: VERIFIED, PENDING_VERIFICATION, UNVERIFIED",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Flag indicating whether institution is currently active",
    )

    # Relationships (financial records and users are preserved, not orphan-deleted)
    users: Mapped[List["User"]] = relationship(
        back_populates="institution",
        passive_deletes=True,
    )
    fdrs: Mapped[List["FDRInstrument"]] = relationship(
        back_populates="institution",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Institution(code='{self.institution_code}', name='{self.institution_name}')>"
