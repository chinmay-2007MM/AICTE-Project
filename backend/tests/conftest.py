import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.main import app
from app.core.config import Settings, get_settings


@pytest.fixture
def client():
    """Provides a synchronous TestClient for testing FastAPI routes."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def custom_settings(monkeypatch):
    """Provides a custom Settings instance for configuration tests."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    return Settings(
        PROJECT_NAME="Test Portal",
        ENVIRONMENT="testing",
        DEBUG=False,
        POSTGRES_SERVER="test-db-host",
        POSTGRES_PORT=5432,
        POSTGRES_USER="test_user",
        POSTGRES_PASSWORD="test_password",
        POSTGRES_DB="test_db",
        DATABASE_URL=None,
    )


@pytest.fixture
def db_session():
    """
    Provides a transactional database session for model tests.
    Rolls back the outer transaction after each test to keep database clean.
    """
    from app.core.database import engine
    from sqlalchemy.orm import Session

    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, expire_on_commit=False)

    yield session

    session.close()
    if transaction.is_active:
        transaction.rollback()
    connection.close()


@pytest.fixture
def auth_client(db_session):
    """
    TestClient that shares the transactional db_session via dependency_overrides
    so test data is immediately visible to endpoints and cleanly rolled back.
    """
    from app.core.database import get_db

    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def user_factory(db_session):
    """Factory creating test users with hashed passwords and roles."""
    import uuid
    from sqlalchemy import select
    from app.core.security import get_password_hash
    from app.models.user import User, UserRole

    def _create_user(
        email: str,
        role: UserRole = UserRole.INSTITUTION_STAFF,
        institution_id: uuid.UUID = None,
        password: str = "TestPassword123!",
        full_name: str = "Test User",
        is_active: bool = True,
    ) -> User:
        norm_email = email.lower().strip()
        existing = db_session.execute(select(User).where(User.email == norm_email)).scalars().first()
        role_val = role.value if isinstance(role, UserRole) else str(role)
        if existing:
            existing.role = role_val
            if institution_id is not None:
                existing.institution_id = institution_id
            existing.is_active = is_active
            db_session.flush()
            return existing

        user = User(
            id=uuid.uuid4(),
            email=norm_email,
            hashed_password=get_password_hash(password),
            full_name=full_name,
            role=role_val,
            institution_id=institution_id,
            is_active=is_active,
        )
        db_session.add(user)
        db_session.flush()
        return user

    return _create_user


@pytest.fixture
def institution_factory(db_session):
    """Factory creating test institutions."""
    import uuid
    from sqlalchemy import select
    from app.models.institution import Institution

    def _create_institution(
        code: str,
        name: str = "Test Engineering College",
        is_active: bool = True,
    ) -> Institution:
        norm_code = code.strip()
        existing = db_session.execute(select(Institution).where(Institution.institution_code == norm_code)).scalars().first()
        if existing:
            existing.institution_name = name.strip()
            existing.is_active = is_active
            db_session.flush()
            return existing

        inst = Institution(
            id=uuid.uuid4(),
            institution_code=norm_code,
            institution_name=name.strip(),
            is_active=is_active,
        )
        db_session.add(inst)
        db_session.flush()
        return inst

    return _create_institution

