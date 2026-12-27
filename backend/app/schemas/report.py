from typing import Any, Dict, List
from pydantic import BaseModel


class InventoryReportResponse(BaseModel):
    total_instruments: int
    total_principal_inr: str
    currency: str
    distribution: Dict[str, Any]
    generated_at: str


class MaturityQueueItem(BaseModel):
    id: str
    reference_number: str
    fdr_number: str
    bank_name: str
    principal_amount: str
    maturity_date: str
    days_remaining: int
    status: str


class MaturityReportResponse(BaseModel):
    reference_date: str
    overdue_count: int
    upcoming_count: int
    overdue_instruments: List[MaturityQueueItem]
    upcoming_instruments: List[MaturityQueueItem]
