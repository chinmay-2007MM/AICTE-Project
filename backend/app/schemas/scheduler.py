from datetime import date, datetime
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict


class SchedulerStatusResponse(BaseModel):
    running: bool
    state: str
    timezone: str
    active_jobs_count: int
    worker_pid: int
    started_at: Optional[datetime] = None
    scheduler_type: str = "APScheduler BackgroundScheduler"

    model_config = ConfigDict(from_attributes=True)


class JobInfoResponse(BaseModel):
    job_id: str
    name: str
    trigger: str
    next_run_time: Optional[datetime] = None
    last_status: Optional[str] = None
    last_run_time: Optional[datetime] = None
    last_duration_ms: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class JobHistoryResponse(BaseModel):
    id: uuid.UUID
    job_id: str
    job_name: str
    status: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    items_scanned: int = 0
    items_processed: int = 0
    error_message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    triggered_by: str = "SCHEDULED"

    model_config = ConfigDict(from_attributes=True)


class JobHistoryListResponse(BaseModel):
    items: List[JobHistoryResponse]
    total: int
    page: int
    page_size: int


class RunJobResponse(BaseModel):
    job_id: str
    job_name: str
    status: str
    duration_ms: Optional[int] = None
    items_scanned: int = 0
    items_processed: int = 0
    details: Optional[Dict[str, Any]] = None
    message: str


class MaturitySummaryCounts(BaseModel):
    total_active: int = 0
    upcoming_90: int = 0
    upcoming_60: int = 0
    upcoming_30: int = 0
    upcoming_15: int = 0
    due_today: int = 0
    overdue: int = 0


class MaturityItemResponse(BaseModel):
    id: uuid.UUID
    reference_number: str
    fdr_number: str
    bank_name: str
    principal_amount: float
    currency: str = "INR"
    issue_date: date
    maturity_date: date
    days_to_maturity: int
    status: str
    category: str
    institution_id: uuid.UUID
    institution_name: Optional[str] = None
    institution_code: Optional[str] = None
    official_email: Optional[str] = None
    official_phone: Optional[str] = None
    email_status: Optional[str] = None
    sms_status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class TriggerInstituteNotificationRequest(BaseModel):
    event_type: str = "OFFICIAL_INSTITUTE_ALERT"
    custom_note: Optional[str] = None


class TriggerInstituteNotificationResponse(BaseModel):
    fdr_id: str
    reference_number: str
    fdr_number: str
    institution_id: str
    institution_name: str
    institution_code: str
    official_email: str
    official_phone: str
    email_notification: Dict[str, Any]
    sms_notification: Dict[str, Any]
    message: str


class MaturityOverviewResponse(BaseModel):
    summary: MaturitySummaryCounts
    items: List[MaturityItemResponse]
    total: int
    page: int
    page_size: int


class FDRReminderHistoryResponse(BaseModel):
    fdr_id: uuid.UUID
    fdr_number: str
    reference_number: str
    maturity_date: date
    days_to_maturity: int
    alerts: List[Dict[str, Any]]
    notifications: List[Dict[str, Any]]

