from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from app.core.config import get_settings
from app.core.database import check_db_connection

router = APIRouter()
settings = get_settings()


@router.get(
    "/health",
    summary="Liveness Health Check",
    description="Returns status of the FastAPI backend application.",
    status_code=status.HTTP_200_OK,
)
def get_health():
    """Liveness probe to confirm backend is running."""
    return {
        "status": "ok",
        "app": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get(
    "/health/ready",
    summary="Readiness Health Check",
    description="Checks whether the configured PostgreSQL database is reachable.",
)
def get_readiness():
    """Readiness probe checking database connectivity."""
    is_connected, detail = check_db_connection()
    if is_connected:
        return {
            "status": "ready",
            "database": "connected",
        }
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "not_ready",
            "database": "disconnected",
            "detail": detail,
        },
    )
