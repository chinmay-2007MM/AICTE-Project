import pytest
from app.core.security import create_access_token
from app.models.user import UserRole


def test_login_success(auth_client, user_factory):
    user = user_factory(
        email="officer@aicte.gov.in",
        role=UserRole.VERIFICATION_OFFICER,
        password="SecurePassword2026!",
    )
    res = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "officer@aicte.gov.in", "password": "SecurePassword2026!"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["email"] == "officer@aicte.gov.in"
    assert data["role"] == "VERIFICATION_OFFICER"


def test_login_invalid_password(auth_client, user_factory):
    user_factory(email="staff@nit.edu", password="CorrectPassword123")
    res = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "staff@nit.edu", "password": "WrongPassword!"},
    )
    assert res.status_code == 401
    assert "Incorrect email or password" in res.json()["detail"]


def test_login_inactive_user(auth_client, user_factory):
    user_factory(email="disabled@inst.edu", password="Password123!", is_active=False)
    res = auth_client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@inst.edu", "password": "Password123!"},
    )
    assert res.status_code == 403
    assert "inactive" in res.json()["detail"].lower()


def test_get_me_authenticated(auth_client, user_factory):
    user = user_factory(email="me@aicte.gov.in", role=UserRole.AUDITOR)
    token = create_access_token(subject=str(user.id), role=user.role)
    headers = {"Authorization": f"Bearer {token}"}

    res = auth_client.get("/api/v1/auth/me", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == "me@aicte.gov.in"
    assert data["role"] == "AUDITOR"


def test_get_me_unauthenticated(auth_client):
    res = auth_client.get("/api/v1/auth/me")
    assert res.status_code == 401


def test_admin_register_user_success(auth_client, user_factory, institution_factory):
    admin = user_factory(email="admin@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    inst = institution_factory(code="AICTE-REG-001", name="IIT Delhi")

    payload = {
        "email": "new.staff@iitd.ac.in",
        "password": "StrongPassword2026!",
        "full_name": "Prof. Sharma",
        "role": "INSTITUTION_STAFF",
        "institution_id": str(inst.id),
    }
    res = auth_client.post("/api/v1/auth/register", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "new.staff@iitd.ac.in"
    assert data["role"] == "INSTITUTION_STAFF"
    assert data["institution_id"] == str(inst.id)


def test_non_admin_cannot_register_user(auth_client, user_factory):
    staff = user_factory(email="unauthorized.staff@college.edu", role=UserRole.INSTITUTION_STAFF)
    token = create_access_token(subject=str(staff.id), role=staff.role)
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "email": "hacker@evil.com",
        "password": "Password123!",
        "full_name": "Unauthorized User",
        "role": "SYSTEM_ADMIN",
    }
    res = auth_client.post("/api/v1/auth/register", json=payload, headers=headers)
    assert res.status_code == 403
