"""
SQLAlchemy ORM models package for AICTE Security Deposit & FDR Management Portal.
All domain models are exported here to ensure registration in Base.metadata for Alembic autogeneration.
"""
from app.models.base import Base, TimestampMixin
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.models.fdr import (
    FDRInstrument,
    FDRStatus,
    DocumentReviewStatus,
    SourceVerificationStatus,
    FDRDocument,
)
from app.models.verification import (
    Extraction,
    Discrepancy,
    DiscrepancyStatus,
    VerificationCheck,
)
from app.models.workflow import (
    ReleaseRequest,
    ReleaseRequestStatus,
    RenewalLink,
)
from app.models.alert import MaturityAlert
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.audit import AuditEvent, GENESIS_HASH
from app.models.policy import (
    Policy,
    PolicyVersion,
    PolicyEvaluationLog,
    PolicyCategory,
    PolicyStatus,
    PolicyDecision,
)
from app.models.scheduler import JobExecutionHistory

__all__ = [
    "Base",
    "TimestampMixin",
    "Institution",
    "User",
    "UserRole",
    "FDRInstrument",
    "FDRStatus",
    "DocumentReviewStatus",
    "SourceVerificationStatus",
    "FDRDocument",
    "Extraction",
    "Discrepancy",
    "DiscrepancyStatus",
    "VerificationCheck",
    "ReleaseRequest",
    "ReleaseRequestStatus",
    "RenewalLink",
    "MaturityAlert",
    "Notification",
    "NotificationChannel",
    "NotificationStatus",
    "AuditEvent",
    "GENESIS_HASH",
    "Policy",
    "PolicyVersion",
    "PolicyEvaluationLog",
    "PolicyCategory",
    "PolicyStatus",
    "PolicyDecision",
    "JobExecutionHistory",
]
