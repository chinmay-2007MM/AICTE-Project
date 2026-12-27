from datetime import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class InstitutionCreate(BaseModel):
    institution_code: str = Field(..., min_length=2, max_length=50, description="Permanent Institute ID / Code")
    institution_name: str = Field(..., min_length=2, max_length=255)
    address: Optional[str] = None
    state: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    accounts_officer_email: Optional[str] = Field(default=None, description="Official email of the Accounts Officer")
    principal_email: Optional[str] = Field(default=None, description="Official email of the Principal / Director")
    email_notification_enabled: bool = True
    sms_notification_enabled: bool = True
    contact_verification_status: str = "VERIFIED"
    is_active: bool = True


class InstitutionUpdate(BaseModel):
    institution_name: Optional[str] = None
    address: Optional[str] = None
    state: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    accounts_officer_email: Optional[str] = None
    principal_email: Optional[str] = None
    email_notification_enabled: Optional[bool] = None
    sms_notification_enabled: Optional[bool] = None
    contact_verification_status: Optional[str] = None
    is_active: Optional[bool] = None


class InstitutionResponse(BaseModel):
    id: uuid.UUID
    institution_code: str
    institution_name: str
    address: Optional[str] = None
    state: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    accounts_officer_email: Optional[str] = None
    principal_email: Optional[str] = None
    email_notification_enabled: bool = True
    sms_notification_enabled: bool = True
    contact_verification_status: str = "VERIFIED"
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
