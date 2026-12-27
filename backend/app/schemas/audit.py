from datetime import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict


class AuditEventResponse(BaseModel):
    id: uuid.UUID
    actor_id: Optional[uuid.UUID] = None
    actor_email: Optional[str] = None
    action: str
    target_type: str
    target_id: str
    client_ip: Optional[str] = None
    user_agent: Optional[str] = None
    event_metadata: Optional[Dict[str, Any]] = None
    previous_state: Optional[Dict[str, Any]] = None
    new_state: Optional[Dict[str, Any]] = None
    payload_hash: Optional[str] = None
    previous_hash: Optional[str] = None
    event_hash: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditVerificationResponse(BaseModel):
    is_valid: bool
    total_events: int
    chain_status: str
    latest_hash: Optional[str] = None
    tampered_event_id: Optional[str] = None
    tampered_event_index: Optional[int] = None
    action: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None
