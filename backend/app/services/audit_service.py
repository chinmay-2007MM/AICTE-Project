from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.audit import AuditEvent, GENESIS_HASH
from app.models.user import User


def serialize_for_json(obj: Any) -> Any:
    """Recursively converts Decimals, UUIDs, and dates to strings for safe JSON serialization."""
    if isinstance(obj, dict):
        return {str(k): serialize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [serialize_for_json(i) for i in obj]
    elif isinstance(obj, Decimal):
        return str(obj)
    elif isinstance(obj, (datetime, date, uuid.UUID)):
        return str(obj)
    return obj


def record_audit_event(
    db: Session,
    action: str,
    target_type: str,
    target_id: str,
    actor: Optional[User] = None,
    event_metadata: Optional[Dict[str, Any]] = None,
    previous_state: Optional[Dict[str, Any]] = None,
    new_state: Optional[Dict[str, Any]] = None,
    client_ip: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditEvent:
    """
    Transactionally records an audit event and appends it to the tamper-evident hash chain.
    Uses PostgreSQL transaction advisory lock to eliminate concurrent chain forks.
    """
    # Serialize audit chain appending in PostgreSQL across concurrent workers
    try:
        bind = db.get_bind()
        if bind and bind.dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(84729103)"))
    except Exception:
        pass

    # Find the most recent audit event with a valid hash to get the previous event_hash
    last_event_query = (
        select(AuditEvent)
        .where(AuditEvent.event_hash.is_not(None))
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(1)
    )
    last_event = db.execute(last_event_query).scalars().first()
    prev_hash = last_event.event_hash if (last_event and last_event.event_hash) else GENESIS_HASH

    safe_metadata = serialize_for_json(event_metadata or {})
    safe_prev_state = serialize_for_json(previous_state or {})
    safe_new_state = serialize_for_json(new_state or {})

    event = AuditEvent(
        id=uuid.uuid4(),
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        client_ip=client_ip,
        user_agent=user_agent,
        event_metadata=safe_metadata,
        previous_state=safe_prev_state,
        new_state=safe_new_state,
        created_at=datetime.now(timezone.utc),
    )
    # Compute cryptographic hashes
    event.compute_hashes(prev_hash=prev_hash)

    db.add(event)
    return event


def verify_audit_chain(db: Session) -> Dict[str, Any]:
    """
    Cryptographically verifies the integrity of the entire audit event hash chain.
    Returns status summary indicating whether the chain is INTACT or TAMPERED.
    """
    events_query = (
        select(AuditEvent)
        .where(AuditEvent.event_hash.is_not(None))
        .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    )
    events: List[AuditEvent] = list(db.execute(events_query).scalars().all())

    if not events:
        return {
            "is_valid": True,
            "total_events": 0,
            "chain_status": "EMPTY",
            "message": "Audit chain is empty. No events recorded yet.",
        }

    expected_prev_hash = GENESIS_HASH

    for idx, event in enumerate(events):
        canonical_payload = event.calculate_canonical_payload()
        recomputed_payload_hash = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

        # Check payload integrity
        if event.payload_hash and event.payload_hash != recomputed_payload_hash:
            return {
                "is_valid": False,
                "total_events": len(events),
                "chain_status": "TAMPERED",
                "tampered_event_id": str(event.id),
                "tampered_event_index": idx,
                "action": event.action,
                "error": "Payload hash mismatch: event attributes have been altered.",
            }

        # Check hash chain link
        recomputed_event_hash = hashlib.sha256(
            (canonical_payload + expected_prev_hash).encode("utf-8")
        ).hexdigest()

        if event.previous_hash and event.previous_hash != expected_prev_hash:
            return {
                "is_valid": False,
                "total_events": len(events),
                "chain_status": "CHAIN_BROKEN",
                "tampered_event_id": str(event.id),
                "tampered_event_index": idx,
                "action": event.action,
                "error": "Chain linkage broken: previous_hash does not match predecessor.",
            }

        if event.event_hash and event.event_hash != recomputed_event_hash:
            return {
                "is_valid": False,
                "total_events": len(events),
                "chain_status": "TAMPERED",
                "tampered_event_id": str(event.id),
                "tampered_event_index": idx,
                "action": event.action,
                "error": "Event hash mismatch: hash calculation failed verification.",
            }

        expected_prev_hash = event.event_hash or recomputed_event_hash

    return {
        "is_valid": True,
        "total_events": len(events),
        "chain_status": "INTACT",
        "latest_hash": expected_prev_hash,
        "message": "Audit chain verification passed. All events are cryptographically intact.",
    }
