import pytest
from app.core.security import create_access_token
from app.models.user import UserRole
from app.services.audit_service import record_audit_event


def test_audit_chain_intact(auth_client, user_factory, db_session):
    admin = user_factory(email="sec.admin@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    # Record several consecutive events
    for i in range(3):
        record_audit_event(
            db=db_session,
            action=f"TEST_CHAIN_ACTION_{i}",
            target_type="test_entity",
            target_id=f"TEST-{i}",
            actor=admin,
            event_metadata={"step": i},
        )
    db_session.flush()

    res = auth_client.post("/api/v1/audit-events/verify-chain", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["is_valid"] is True
    assert data["chain_status"] == "INTACT"
    assert data["total_events"] >= 3


def test_audit_chain_detects_tampering(auth_client, user_factory, db_session):
    """
    Blueprint Scenario T16:
    When an audit event payload in the database is modified by an attacker,
    the cryptographic hash chain verifier detects the integrity failure.
    """
    admin = user_factory(email="tamper.checker@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    ev1 = record_audit_event(
        db=db_session,
        action="LEGITIMATE_DEPOSIT",
        target_type="fdr",
        target_id="FDR-TAMPER-01",
        actor=admin,
    )
    db_session.flush()

    ev2 = record_audit_event(
        db=db_session,
        action="LEGITIMATE_SUBMISSION",
        target_type="fdr",
        target_id="FDR-TAMPER-02",
        actor=admin,
    )
    db_session.flush()

    # Simulate tampering: directly alter the action of ev1 in the database
    ev1.action = "TAMPERED_ACTION_BY_ATTACKER"
    db_session.flush()

    # Verify chain: verifier MUST detect tampering
    res = auth_client.post("/api/v1/audit-events/verify-chain", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["is_valid"] is False
    assert data["chain_status"] in ("TAMPERED", "CHAIN_BROKEN")
    assert data["tampered_event_id"] == str(ev1.id)
