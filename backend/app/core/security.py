import time
from collections import defaultdict
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional
import uuid
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.user import User, UserRole

settings = get_settings()

security_bearer = HTTPBearer(auto_error=False)

# In-memory rate limiting for login attempts
_login_failures: Dict[str, List[float]] = defaultdict(list)


def check_login_rate_limit(key: str, max_attempts: int = 15, window_seconds: int = 300) -> None:
    """Enforces sliding-window rate limit on authentication attempts."""
    now = time.time()
    attempts = [t for t in _login_failures[key] if now - t < window_seconds]
    _login_failures[key] = attempts
    if len(attempts) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 5 minutes before retrying.",
        )


def record_login_failure(key: str) -> None:
    """Registers a failed login attempt timestamp."""
    _login_failures[key].append(time.time())


def clear_login_failures(key: str) -> None:
    """Clears failed login attempt history on successful authentication."""
    _login_failures.pop(key, None)


def reset_all_login_failures() -> None:
    """Clears all tracked in-memory login failure counts."""
    _login_failures.clear()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifies a plain password against the stored bcrypt hash.
    Safely rejects empty, None, or malformed hashes without crashing.
    """
    if not plain_password or not hashed_password:
        return False
    if not isinstance(hashed_password, str) or not hashed_password.startswith(("$2a$", "$2b$", "$2y$")):
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Generates a secure bcrypt hash for the given plain password with cost factor 12."""
    if not password or len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long.",
        )
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def create_access_token(
    subject: str,
    role: str,
    institution_id: Optional[uuid.UUID] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Generates a signed JWT access token containing subject, role, and institution scope."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "role": str(role),
        "institution_id": str(institution_id) if institution_id else None,
        "iat": now,
        "exp": expire,
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    if isinstance(encoded_jwt, bytes):
        encoded_jwt = encoded_jwt.decode("utf-8")
    return str(encoded_jwt)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodes and validates a JWT access token, raising 401 if invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency resolving the authenticated User from the Bearer token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    payload = decode_access_token(token)
    user_id_str: Optional[str] = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject identifier is missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier format.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, user_uuid)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deleted.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account. Contact your administrator.",
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """FastAPI dependency factory enforcing role-based permissions."""
    allowed_values = {r.value if isinstance(r, UserRole) else str(r) for r in allowed_roles}

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_role_str = current_user.role
        if user_role_str not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {', '.join(allowed_values)}",
            )
        return current_user

    return role_checker


def enforce_institution_scope(current_user: User, resource_institution_id: uuid.UUID) -> None:
    """
    Enforces multi-tenant institution data isolation.
    - Central AICTE admins, officers, and auditors can view records across all institutions.
    - Institutional staff can only access records belonging strictly to their own institution.
    """
    # Officers / Admins / Auditors have central scope
    central_roles = {
        UserRole.SYSTEM_ADMIN.value,
        UserRole.APPROVAL_OFFICER.value,
        UserRole.VERIFICATION_OFFICER.value,
        UserRole.AUDITOR.value,
    }
    if current_user.role in central_roles:
        return

    # Institutional users are strictly scoped to their institution_id
    if not current_user.institution_id or current_user.institution_id != resource_institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Cross-institution data access is strictly prohibited.",
        )
