from datetime import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    """Schema representing a persistent notification record."""
    id: uuid.UUID
    fdr_id: Optional[uuid.UUID] = None
    institution_id: Optional[uuid.UUID] = None
    recipient: str
    channel: str
    event_type: str
    subject: str
    body: str
    html_body: Optional[str] = None
    sender_email: Optional[str] = None
    template_id: Optional[str] = None
    template_version: Optional[str] = None
    status: str
    attempt_count: int
    max_attempts: int
    idempotency_key: str
    provider_type: str
    provider_reference: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    sanitized_response: Optional[Dict[str, Any]] = None
    next_retry_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationBatchSummary(BaseModel):
    """Summary metrics of a batch notification dispatch execution."""
    scanned_count: int
    delivered_count: int
    simulated_count: int
    retried_count: int
    failed_count: int


class NotificationProviderStatusResponse(BaseModel):
    """Diagnostic health and simulation status of configured notification providers."""
    email_provider: Dict[str, Any]
    sms_provider: Dict[str, Any]
    settings: Dict[str, Any] = Field(default_factory=dict)


class ManualTestEmailRequest(BaseModel):
    """Request payload to trigger a real test email dispatch."""
    institution_id: Optional[uuid.UUID] = None
    template_id: str = Field(default="ADMIN_MANUAL_TEST", description="Template identifier to test")
    target_contact: str = Field(default="accounts_officer", description="Target role: accounts_officer or principal")
    custom_recipient: Optional[str] = Field(default=None, description="Optional custom recipient email")
    custom_note: Optional[str] = Field(default=None, description="Demonstration directive or custom note")
    app_password: Optional[str] = Field(default=None, description="Google App Password (16 chars) for real Gmail SMTP dispatch")


class ConfigureEmailCredentialsRequest(BaseModel):
    """Request payload to configure Gmail SMTP or App Password credentials."""
    smtp_password: str = Field(..., description="Google App Password (16 characters) or SMTP password")
    smtp_user: Optional[str] = Field(default="admin.aicte@gmail.com", description="Gmail account address")
    sender_email: Optional[str] = Field(default="admin.aicte@gmail.com", description="Sender display email")


class ManualTestEmailResponse(BaseModel):
    """Result of manual demonstration email dispatch."""
    notification_id: str
    recipient: str
    sender_email: str
    status: str
    provider_type: str
    provider_reference: Optional[str] = None
    template_id: str
    subject: str
    sent_at: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    sanitized_response: Optional[Dict[str, Any]] = None
    message: str


class GmailStatusResponse(BaseModel):
    """Health and status of Google Gmail API OAuth 2.0 integration."""
    status: str
    provider: str
    mode: str
    configured: bool
    token_exists: bool
    token_path: str
    sender_email: str
    demo_mode: bool
    allowlist: Optional[list[str]] = None
    allowlist_count: Optional[int] = None
    scopes: Optional[list[str]] = None
    token_expired: Optional[bool] = None
    message: str
    error: Optional[str] = None
