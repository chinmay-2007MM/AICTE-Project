from fastapi import APIRouter
from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.institutions import router as institutions_router
from app.api.v1.fdrs import router as fdrs_router
from app.api.v1.documents import router as documents_router, direct_doc_router
from app.api.v1.verifications import router as verifications_router
from app.api.v1.release_requests import router as release_requests_router
from app.api.v1.renewals import router as renewals_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.reports import router as reports_router
from app.api.v1.audit import router as audit_router
from app.api.v1.policies import router as policies_router
from app.api.v1.scheduler import router as scheduler_router

api_v1_router = APIRouter()

# Health endpoints
api_v1_router.include_router(health_router, tags=["Health"])

# Core Domain & Workflow endpoints
api_v1_router.include_router(auth_router)
api_v1_router.include_router(institutions_router)
api_v1_router.include_router(fdrs_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(direct_doc_router)
api_v1_router.include_router(verifications_router)
api_v1_router.include_router(release_requests_router)
api_v1_router.include_router(renewals_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(policies_router)
api_v1_router.include_router(scheduler_router)
