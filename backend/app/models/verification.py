import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, Optional
from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.fdr import FDRDocument, FDRInstrument


class DiscrepancyStatus(str, enum.Enum):
    """Status of field-level discrepancies detected during OCR or bank verification."""
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    WAIVED_WITH_REASON = "WAIVED_WITH_REASON"


class Extraction(Base):
    """
    Extracted fields and provenance produced by OCR or parser (e.g. Docling).
    """
    __tablename__ = "extractions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("fdr_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Associated document from which text was extracted",
    )
    engine: Mapped[str] = mapped_column(
        String(50),
        default="heuristic-pdf",
        nullable=False,
        comment="Extraction engine or model (e.g. docling-v1, heuristic-pdf, simulated)",
    )
    extracted_fields: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Key-value mapping of candidate fields extracted from document",
    )
    confidence: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Overall extraction confidence score (0.0 to 1.0 or percentage)",
    )
    provenance_text: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
        comment="Raw text snippet or bounding coordinates providing evidence",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    document: Mapped["FDRDocument"] = relationship(
        back_populates="extractions",
    )

    def __repr__(self) -> str:
        return f"<Extraction(engine='{self.engine}', doc_id='{self.document_id}')>"


class Discrepancy(Base):
    """
    Discrepancy record tracking mismatches between submitted data and OCR/bank verification.
    """
    __tablename__ = "discrepancies"
    __table_args__ = (
        Index("ix_discrepancy_fdr_status", "fdr_id", "status"),
    )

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
    field_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="Field exhibiting mismatch (e.g. principal_amount, maturity_date, fdr_number)",
    )
    submitted_value: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Value entered by institution staff",
    )
    extracted_value: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Value detected via OCR or external verification source",
    )
    severity: Mapped[str] = mapped_column(
        String(20),
        default="CRITICAL",
        nullable=False,
        comment="Severity level: CRITICAL, WARNING, INFO",
    )
    status: Mapped[DiscrepancyStatus] = mapped_column(
        Enum(DiscrepancyStatus, name="discrepancy_status_enum", native_enum=False),
        default=DiscrepancyStatus.OPEN,
        nullable=False,
        index=True,
        comment="Current status of the discrepancy",
    )
    resolution_note: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Mandatory reason or explanation when resolving or waiving",
    )
    resolved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who resolved or waived the discrepancy",
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    fdr: Mapped["FDRInstrument"] = relationship(
        back_populates="discrepancies",
    )

    def __repr__(self) -> str:
        return f"<Discrepancy(field='{self.field_name}', status='{self.status.value}')>"


class VerificationCheck(Base):
    """
    Audit log of external or simulated bank verification attempts.
    """
    __tablename__ = "verification_checks"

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
    provider: Mapped[str] = mapped_column(
        String(100),
        default="Prism-Bank-API-Mock",
        nullable=False,
        comment="Verification provider name",
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        default="SIMULATED",
        nullable=False,
        comment="Must explicitly state SIMULATED in prototype mode",
    )
    request_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Correlation request ID for tracking",
    )
    result: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Outcome code (e.g. MATCH_SIMULATED, MISMATCH_SIMULATED, EXPIRED_SIMULATED, etc.)",
    )
    response_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Structured payload of verification response",
    )
    checked_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    fdr: Mapped["FDRInstrument"] = relationship(
        back_populates="verification_checks",
    )

    def __repr__(self) -> str:
        return f"<VerificationCheck(fdr='{self.fdr_id}', result='{self.result}')>"
