import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Optional
from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.fdr import FDRInstrument


class MaturityAlert(Base):
    """
    Maturity notification and alert records generated idempotently by background checks.
    """
    __tablename__ = "maturity_alerts"
    __table_args__ = (
        UniqueConstraint("fdr_id", "alert_type", name="uq_fdr_alert_type"),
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
        comment="Associated FDR instrument nearing or past maturity",
    )
    alert_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="Alert category (e.g. MATURITY_IN_90_DAYS, MATURITY_IN_30_DAYS, MATURED, OVERDUE)",
    )
    due_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="FDR maturity date being alerted",
    )
    threshold_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Threshold boundary in days relative to current date",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        nullable=False,
        comment="Status: PENDING, ACKNOWLEDGED, RESOLVED",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    fdr: Mapped["FDRInstrument"] = relationship(
        foreign_keys=[fdr_id],
    )

    def __repr__(self) -> str:
        return f"<MaturityAlert(fdr='{self.fdr_id}', type='{self.alert_type}', due='{self.due_date}')>"
