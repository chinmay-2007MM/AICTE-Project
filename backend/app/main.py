from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import get_settings
from app.api.v1 import api_v1_router
from app.api.v1.health import router as health_router
from app.services.scheduler_service import scheduler_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("aicte-fdr-portal")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages application lifecycle: starts and stops APScheduler background workers."""
    if settings.SCHEDULER_ENABLED:
        try:
            scheduler_service.start()
        except Exception as e:
            logger.warning(f"Could not start scheduler on startup: {e}")
    yield
    if settings.SCHEDULER_ENABLED:
        try:
            scheduler_service.shutdown()
        except Exception as e:
            logger.warning(f"Error shutting down scheduler: {e}")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend API for AICTE Security Deposit & FDR Management Portal.",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS
origins = list(settings.CORS_ORIGINS) if settings.CORS_ORIGINS else []
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|172\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root level health checks (e.g. for container orchestrators and probes)
app.include_router(health_router)

# Versioned API routes
app.include_router(api_v1_router, prefix=settings.API_V1_STR)


@app.get("/", summary="Root Index", include_in_schema=False)
def root_index():
    """Index endpoint providing API information and documentation link."""
    return {
        "portal": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "operational",
        "docs_url": "/docs",
        "health_check": "/health",
        "readiness_check": "/health/ready",
    }


from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Pass-through for standard HTTP exceptions with appropriate status codes."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handles Pydantic request validation errors safely."""
    from fastapi.encoders import jsonable_encoder
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": jsonable_encoder(exc.errors())},
    )


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    """Handles database uniqueness and foreign key constraint race violations safely."""
    logger.warning(f"Database constraint violation on {request.method} {request.url.path}: {exc}")
    orig_msg = str(getattr(exc, "orig", exc))
    detail = "A database constraint violation occurred (e.g. duplicate key or state invariant conflict)."
    if "uq_" in orig_msg or "unique" in orig_msg.lower():
        detail = "A resource with these unique identifiers or state already exists."
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": detail},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Catch-all unhandled server exception handler returning structured error JSON."""
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": "An unexpected error occurred on the server.",
            "detail": str(exc) if settings.DEBUG else None,
        },
    )
