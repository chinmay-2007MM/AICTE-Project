import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.institution import Institution
    from app.models.verification import Discrepancy, Extraction, VerificationCheck
    from app.models.workflow import ReleaseRequest


class FDRStatus(str, enum.Enum):
    """
    Instrument lifecycle status.

    Design Rule:
    Strictly restricted to instrument lifecycle progression. Does not combine
    or conflate document review, source verification, discrepancy, or release-request
    status, which are managed independently.
    """
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    ACTIVE = "ACTIVE"
    EXPIRING = "EXPIRING"
    MATURED = "MATURED"
    REPLACED = "REPLACED"
    RELEASED = "RELEASED"
    CLOSED = "CLOSED"


class DocumentReviewStatus(str, enum.Enum):
    """Document evidence review status (orthogonal to instrument lifecycle)."""
    NOT_REVIEWED = "NOT_REVIEWED"
    IN_REVIEW = "IN_REVIEW"
    NEEDS_CORRECTION = "NEEDS_CORRECTION"
    REVIEWED = "REVIEWED"


class SourceVerificationStatus(str, enum.Enum):
    """Source verification status against issuing bank / mock adapter."""
    NOT_CHECKED = "NOT_CHECKED"
    SIMULATED_MATCH = "SIMULATED_MATCH"
    SIMULATED_MISMATCH = "SIMULATED_MISMATCH"
    SOURCE_CONFIRMED = "SOURCE_CONFIRMED"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


class FDRInstrument(Base, TimestampMixin):
    """
    Security Deposit / Fixed Deposit Receipt (FDR) instrument entity.

    Duplicate-Prevention Rule:
    FDR instrument numbers are assigned within the operational domain of individual banks.
    Treating the instrument number as globally unique would cause false-positive collision
    errors between unrelated banks. Therefore, duplicate prevention is enforced via a
    composite unique constraint on (bank_name, fdr_number).
    """
    __tablename__ = "fdr_instruments"
    __table_args__ = (
        UniqueConstraint(
            "bank_name",
            "fdr_number",
            name="uq_fdr_bank_instrument_number",
        ),
        CheckConstraint(
            "principal_amount > 0",
            name="ck_fdr_positive_principal",
        ),
        CheckConstraint(
            "maturity_date >= issue_date",
            name="ck_fdr_maturity_after_issue",
        ),
        CheckConstraint(
            "interest_rate IS NULL OR interest_rate >= 0",
            name="ck_fdr_non_negative_interest",
        ),
        Index("ix_fdr_institution_status", "institution_id", "status"),
        Index("ix_fdr_maturity_status", "maturity_date", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    reference_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
        comment="Unique internal portal reference (e.g. FDR-2026-000001)",
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("institutions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Owning educational institution",
    )
    bank_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
        comment="Issuing Scheduled Commercial Bank name",
    )
    branch_name: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        comment="Bank branch name",
    )
    branch_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Bank branch code / identifier",
    )
    ifsc_code: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="IFSC code of the issuing branch",
    )
    fdr_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Bank instrument receipt / account number",
    )
    principal_amount: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        comment="Principal security deposit amount in exact currency",
    )
    currency: Mapped[str] = mapped_column(
        String(10),
        default="INR",
        nullable=False,
        comment="ISO currency code (default: INR)",
    )
    issue_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Date the fixed deposit was created / issued",
    )
    maturity_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
        comment="Maturity date of the instrument",
    )
    interest_rate: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Annual interest rate percentage (e.g. 7.25)",
    )
    beneficiary_name: Mapped[str] = mapped_column(
        String(255),
        default="Member Secretary, AICTE",
        nullable=False,
        comment="Beneficiary designation (default: Member Secretary, AICTE)",
    )
    joint_holder_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Joint account holder name (e.g. Society / Trust President / Secretary)",
    )
    status: Mapped[FDRStatus] = mapped_column(
        Enum(FDRStatus, name="fdr_status_enum", native_enum=False),
        default=FDRStatus.DRAFT,
        nullable=False,
        index=True,
        comment="Instrument lifecycle status",
    )
    review_status: Mapped[DocumentReviewStatus] = mapped_column(
        Enum(DocumentReviewStatus, name="doc_review_status_enum", native_enum=False),
        default=DocumentReviewStatus.NOT_REVIEWED,
        nullable=False,
        index=True,
        comment="Document review status",
    )
    source_verification_status: Mapped[SourceVerificationStatus] = mapped_column(
        Enum(SourceVerificationStatus, name="source_verification_status_enum", native_enum=False),
        default=SourceVerificationStatus.NOT_CHECKED,
        nullable=False,
        index=True,
        comment="External source verification status",
    )

    # Lineage tracking for renewal & replacement
    predecessor_fdr_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Predecessor instrument ID in renewal/replacement chain",
    )
    successor_fdr_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Successor instrument ID in renewal/replacement chain",
    )

    # Relationships
    institution: Mapped["Institution"] = relationship(
        back_populates="fdrs",
    )
    documents: Mapped[List["FDRDocument"]] = relationship(
        back_populates="fdr",
        cascade="all, delete-orphan",
    )
    discrepancies: Mapped[List["Discrepancy"]] = relationship(
        back_populates="fdr",
        cascade="all, delete-orphan",
    )
    verification_checks: Mapped[List["VerificationCheck"]] = relationship(
        back_populates="fdr",
        cascade="all, delete-orphan",
    )
    release_requests: Mapped[List["ReleaseRequest"]] = relationship(
        back_populates="fdr",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<FDRInstrument(ref='{self.reference_number}', "
            f"bank='{self.bank_name}', fdr_no='{self.fdr_number}', "
            f"amount={self.principal_amount}, status='{self.status.value}')>"
        )


class FDRDocument(Base, TimestampMixin):
    """
    Document metadata linked to an FDR instrument.
    """
    __tablename__ = "fdr_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    fdr_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("fdr_instruments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated FDR instrument",
    )
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who uploaded the document",
    )
    document_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Original uploaded document name",
    )
    document_type: Mapped[str] = mapped_column(
        String(50),
        default="FDR_RECEIPT",
        nullable=False,
        comment="Document classification (e.g. FDR_RECEIPT, BANK_CONFIRMATION, RENEWAL_ADVICE)",
    )
    storage_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Internal storage path / object key",
    )
    mime_type: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="MIME media type (e.g. application/pdf, image/jpeg)",
    )
    file_size_bytes: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="File size in bytes",
    )
    checksum_sha256: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256 hash for document integrity verification",
    )
    hash_algorithm: Mapped[str] = mapped_column(
        String(20),
        default="sha256",
        nullable=False,
        comment="Cryptographic hashing algorithm (e.g. sha256)",
    )
    integrity_status: Mapped[str] = mapped_column(
        String(30),
        default="UNVERIFIED",
        nullable=False,
        index=True,
        comment="Document integrity status (VERIFIED, MISMATCH, UNVERIFIED, FILE_UNAVAILABLE)",
    )
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when document hash integrity was last verified",
    )
    integrity_remarks: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Diagnostic remarks or error details from last integrity check",
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Document verification flag",
    )
    review_status: Mapped[DocumentReviewStatus] = mapped_column(
        Enum(DocumentReviewStatus, name="doc_review_status_enum", native_enum=False),
        default=DocumentReviewStatus.NOT_REVIEWED,
        nullable=False,
        comment="Evidence review status",
    )

    # Relationships
    fdr: Mapped["FDRInstrument"] = relationship(
        back_populates="documents",
    )
    extractions: Mapped[List["Extraction"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<FDRDocument(name='{self.document_name}', type='{self.document_type}')>"
