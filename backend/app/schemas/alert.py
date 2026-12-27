from datetime import date, datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict


class AlertResponse(BaseModel):
    id: uuid.UUID
    fdr_id: uuid.UUID
    alert_type: str
    due_date: date
    threshold_days: int
    status: str
    created_at: datetime
    sent_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AlertRunSummary(BaseModel):
    reference_date: str
    scanned_instruments_count: int
    new_alerts_created_count: int
    status_transitions_count: int
    created_alert_types: List[str]
