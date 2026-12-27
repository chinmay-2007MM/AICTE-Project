import hashlib
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import DateTime, Index, JSON, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

GENESIS_HASH = "0" * 64


class AuditEvent(Base):
    """
    Append-only audit trail logging system interactions and domain mutations.

    Design Notes:
    - Implements a tamper-evident hash chain:
      `payload_hash = SHA256(canonical_payload)`
      `event_hash = SHA256(canonical_payload + previous_hash)`
    - Captures non-sensitive operational metadata in `event_metadata`, `previous_state`,
      and `new_state` columns.
    """
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_target", "target_type", "target_id"),
        Index("ix_audit_action_created", "action", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid,
        nullable=True,
        index=True,
        comment="ID of the user who performed the action, or NULL for system actions",
    )
    actor_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Cached email of the actor at the time of the event",
    )
    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Action identifier (e.g. INSTITUTION_CREATED, FDR_SUBMITTED, STATUS_CHANGED)",
    )
    target_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="Type of the target entity (e.g. institution, fdr_instrument, document)",
    )
    target_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="String identifier of the target entity",
    )
    client_ip: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="Client IP address (IPv4 or IPv6)",
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Client user agent string",
    )
    event_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Non-sensitive operational and environmental metadata",
    )
    previous_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Entity state snapshot before the transition",
    )
    new_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="Entity state snapshot after the transition",
    )
    payload_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256 of canonical event payload",
    )
    previous_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Event hash of preceding audit record in the tamper-evident chain",
    )
    event_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256(canonical_payload + previous_hash)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        comment="Timestamp when the audit event was recorded",
    )

    def calculate_canonical_payload(self) -> str:
        """Returns deterministic JSON serialization of core event attributes."""
        canonical_dict = {
            "id": str(self.id),
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": str(self.target_id),
            "created_at": self.created_at.isoformat() if self.created_at else "",
            "previous_state": self.previous_state or {},
            "new_state": self.new_state or {},
        }
        return json.dumps(canonical_dict, sort_keys=True, separators=(",", ":"), default=str)

    def compute_hashes(self, prev_hash: Optional[str] = None) -> None:
        """Computes and assigns payload_hash and event_hash."""
        prev = prev_hash or GENESIS_HASH
        canonical = self.calculate_canonical_payload()
        p_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        e_hash = hashlib.sha256((canonical + prev).encode("utf-8")).hexdigest()
        self.payload_hash = p_hash
        self.previous_hash = prev
        self.event_hash = e_hash

    def __repr__(self) -> str:
        return (
            f"<AuditEvent(action='{self.action}', target='{self.target_type}:{self.target_id}', "
            f"actor='{self.actor_email or self.actor_id}')>"
        )
