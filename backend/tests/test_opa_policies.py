from decimal import Decimal
import pytest
from app.core.security import create_access_token
from app.models.policy import (
    Policy,
    PolicyCategory,
    PolicyDecision,
    PolicyEvaluationLog,
    PolicyStatus,
    PolicyVersion,
)
from app.models.user import UserRole
from app.services.opa_client import OPAClient, get_opa_client
from app.services.policy_service import PolicyService, policy_service
from app.services.rego_compiler import compile_rules_to_rego
from fastapi import HTTPException


# ==============================================================================
# 1. Rego Compiler Tests
# ==============================================================================


def test_rego_compiler_basic_rules():
    rules_def = {
        "default_decision": "ALLOW",
        "rules": [
            {
                "rule_id": "MIN_AMOUNT",
                "action": "DENY",
                "reason_code": "AMOUNT_TOO_LOW",
                "message": "Deposit amount must be at least 50000",
                "logical_operator": "AND",
                "conditions": [
                    {"field": "amount", "operator": "LESS_THAN", "value": 50000}
                ],
            },
            {
                "rule_id": "RESTRICTED_BANK",
                "action": "REQUIRE_REVIEW",
                "reason_code": "COOP_BANK_REVIEW",
                "message": "Cooperative banks require additional scrutiny",
                "logical_operator": "AND",
                "conditions": [
                    {"field": "bank_name", "operator": "CONTAINS", "value": "Cooperative"}
                ],
            },
        ],
    }

    rego = compile_rules_to_rego("test_pkg", rules_def)
    assert "package fdrpravah.policies.general.test_pkg" in rego
    assert "import rego.v1" in rego
    assert "deny_reasons contains msg" in rego
    assert "input.amount < 50000" in rego
    assert "review_reasons contains msg" in rego
    assert 'contains(lower(string(input.bank_name)), lower("Cooperative"))' in rego
    assert 'decision := "deny"' in rego
    assert 'else := "require_review"' in rego
    assert 'else := "allow"' in rego


def test_rego_compiler_operators():
    rules_def = {
        "default_decision": "DENY",
        "rules": [
            {
                "rule_id": "MULTIPLE_OPS",
                "action": "ALLOW",
                "reason_code": "QUALIFIED_FDR",
                "message": "FDR is qualified",
                "logical_operator": "AND",
                "conditions": [
                    {"field": "status", "operator": "EQUALS", "value": "ACTIVE"},
                    {"field": "bank_tier", "operator": "NOT_EQUALS", "value": "UNAPPROVED"},
                    {"field": "amount", "operator": "GREATER_THAN_OR_EQUAL", "value": 100000},
                    {"field": "risk_score", "operator": "LESS_THAN_OR_EQUAL", "value": 5},
                    {"field": "branch", "operator": "IN", "value": ["DELHI", "MUMBAI"]},
                    {"field": "flags", "operator": "NOT_IN", "value": ["DISPUTED", "LITIGATION"]},
                ],
            }
        ],
    }

    rego = compile_rules_to_rego("ops_pkg", rules_def)
    assert 'input.status == "ACTIVE"' in rego
    assert 'input.bank_tier != "UNAPPROVED"' in rego
    assert "input.amount >= 100000" in rego
    assert "input.risk_score <= 5" in rego
    assert 'input.branch in ["DELHI", "MUMBAI"]' in rego
    assert 'not (input.flags in ["DISPUTED", "LITIGATION"])' in rego


# ==============================================================================
# 2. OPA Client & Live Engine Integration Tests
# ==============================================================================


def test_opa_client_health():
    client = get_opa_client()
    health = client.check_health()
    assert health["status"] in ["healthy", "unhealthy"]
    assert "server_url" in health
    assert "latency_ms" in health


def test_opa_client_publish_evaluate_delete():
    client = get_opa_client()

    rules_def = {
        "default_decision": "ALLOW",
        "rules": [
            {
                "rule_id": "TEST_R1",
                "action": "DENY",
                "reason_code": "LIMIT_EXCEEDED",
                "message": "Value exceeds maximum allowed",
                "logical_operator": "AND",
                "conditions": [{"field": "val", "operator": "GREATER_THAN", "value": 100}],
            }
        ],
    }
    rego = compile_rules_to_rego("test_cat", rules_def, code="test_client_flow")
    pkg_path = "fdrpravah.policies.test_cat.test_client_flow"

    # 1. Publish
    res = client.publish_policy("test_client_flow", rego)
    assert res is not None

    # 2. Evaluate with trigger
    eval_denied = client.evaluate(pkg_path, {"val": 150})
    assert eval_denied["allowed"] is False
    assert eval_denied["decision"] == "deny"
    assert any("LIMIT_EXCEEDED" in r for r in eval_denied["reason_codes"])

    # 3. Evaluate without trigger
    eval_allowed = client.evaluate(pkg_path, {"val": 50})
    assert eval_allowed["allowed"] is True
    assert eval_allowed["decision"] == "allow"

    # 4. Clean up / Delete
    del_ok = client.delete_policy("test_client_flow")
    assert del_ok is True


# ==============================================================================
# 3. Policy Lifecycle & Separation of Duties Tests
# ==============================================================================


def test_policy_lifecycle_with_sod_and_rollback(db_session, user_factory):
    author = user_factory(email="policy_author@aicte.gov.in", role=UserRole.APPROVAL_OFFICER)
    approver = user_factory(email="policy_approver@aicte.gov.in", role=UserRole.APPROVAL_OFFICER)

    service = policy_service

    # 1. Author creates draft policy v1
    policy = service.create_policy_draft(
        db=db_session,
        actor=author,
        data={
            "code": "POL-LIFECYCLE-001",
            "name": "Lifecycle Test Policy",
            "category": PolicyCategory.FDR_SUBMISSION.value,
            "rules": {
                "default_decision": "ALLOW",
                "rules": [
                    {
                        "rule_id": "MIN_PRINCIPAL",
                        "action": "DENY",
                        "reason_code": "PRINCIPAL_TOO_LOW",
                        "message": "Minimum principal is 50000",
                        "logical_operator": "AND",
                        "conditions": [{"field": "amount", "operator": "LESS_THAN", "value": 50000}],
                    }
                ],
            },
            "description": "Enforces minimum deposit value",
        },
    )
    assert policy.status == PolicyStatus.DRAFT.value
    assert len(policy.versions) == 1
    v1 = policy.versions[0]
    assert v1.status == PolicyStatus.DRAFT.value
    assert v1.version_number == 1

    # 2. Test in Sandbox without mutating state
    sandbox_res = service.test_policy(
        db=db_session,
        actor=author,
        policy_id=policy.id,
        version_id=None,
        sample_input={"amount": 20000},
    )
    assert sandbox_res["result"]["allowed"] is False
    assert any("PRINCIPAL_TOO_LOW" in r for r in sandbox_res["result"]["reason_codes"])

    # 3. Submit v1 for approval
    submitted_v1 = service.submit_policy_for_approval(db_session, author, policy.id, v1.id)
    assert submitted_v1.status == PolicyStatus.SUBMITTED.value

    # 4. Enforce Separation of Duties: Author cannot approve their own policy!
    with pytest.raises(HTTPException) as exc_info:
        service.review_policy_version(
            db=db_session,
            actor=author,
            policy_id=policy.id,
            version_id=v1.id,
            approved=True,
        )
    assert exc_info.value.status_code == 403
    assert "Separation of duties violation" in exc_info.value.detail

    # 5. Distinct Approver reviews and approves v1
    approved_v1 = service.review_policy_version(
        db=db_session,
        actor=approver,
        policy_id=policy.id,
        version_id=v1.id,
        approved=True,
    )
    assert approved_v1.status == PolicyStatus.APPROVED.value
    assert approved_v1.approved_by == approver.id

    # 6. Activate v1
    activated_policy = service.activate_policy_version(
        db=db_session,
        actor=approver,
        policy_id=policy.id,
        version_id=v1.id,
    )
    assert activated_policy.status == PolicyStatus.ACTIVE.value
    assert activated_policy.active_version_id == v1.id

    # 7. Author updates policy, creating v2 draft
    v2 = service.update_policy_draft(
        db=db_session,
        actor=author,
        policy_id=policy.id,
        data={
            "rules": {
                "default_decision": "ALLOW",
                "rules": [
                    {
                        "rule_id": "MIN_PRINCIPAL_V2",
                        "action": "DENY",
                        "reason_code": "PRINCIPAL_BELOW_100K",
                        "message": "Minimum principal increased to 100000",
                        "logical_operator": "AND",
                        "conditions": [{"field": "amount", "operator": "LESS_THAN", "value": 100000}],
                    }
                ],
            },
            "change_summary": "Raised minimum threshold to 100k",
        },
    )
    assert v2.version_number == 2
    assert v2.status == PolicyStatus.DRAFT.value

    # Submit and approve v2
    service.submit_policy_for_approval(db_session, author, policy.id, v2.id)
    service.review_policy_version(db_session, approver, policy.id, v2.id, approved=True)

    # Activate v2: v1 must be SUPERSEDED
    service.activate_policy_version(db_session, approver, policy.id, v2.id)
    db_session.refresh(v1)
    db_session.refresh(v2)
    assert v1.status == PolicyStatus.SUPERSEDED.value
    assert v2.status == PolicyStatus.ACTIVE.value

    # 8. Controlled Rollback: Roll back from v2 to v1
    rolled_back_policy = service.rollback_policy(
        db=db_session,
        actor=approver,
        policy_id=policy.id,
        target_version_number=1,
        reason="Rollback due to regulatory grace period extension",
    )
    assert rolled_back_policy.status == PolicyStatus.ACTIVE.value
    assert rolled_back_policy.active_version_id == v1.id
    db_session.refresh(v1)
    db_session.refresh(v2)
    assert v1.status == PolicyStatus.ACTIVE.value
    assert v2.status == PolicyStatus.SUPERSEDED.value

    # 9. Retire Policy
    retired_policy = service.retire_policy(
        db=db_session,
        actor=approver,
        policy_id=policy.id,
        reason="Policy obsolete",
    )
    assert retired_policy.status == PolicyStatus.RETIRED.value
    assert retired_policy.active_version_id is None


# ==============================================================================
# 4. REST API Endpoints Tests
# ==============================================================================


def test_policy_api_endpoints(auth_client, user_factory, db_session):
    admin = user_factory(email="policy_admin@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Check OPA Health Endpoint
    res_health = auth_client.get("/api/v1/policies/health", headers=headers)
    assert res_health.status_code == 200
    data_health = res_health.json()
    assert "status" in data_health
    assert data_health["fail_closed"] is True

    # 2. Create Policy via POST /api/v1/policies
    res_create = auth_client.post(
        "/api/v1/policies",
        json={
            "code": "POL-API-TEST-001",
            "name": "API Test Policy",
            "category": "FDR_SUBMISSION",
            "description": "Created via REST API",
            "rules": {
                "default_decision": "ALLOW",
                "rules": [
                    {
                        "rule_id": "TEST_COND",
                        "action": "DENY",
                        "reason_code": "BLOCKED_STATE",
                        "message": "Submission from blocked state",
                        "logical_operator": "AND",
                        "conditions": [{"field": "state", "operator": "EQUALS", "value": "BLOCKED"}],
                    }
                ],
            },
        },
        headers=headers,
    )
    assert res_create.status_code == 201
    policy_data = res_create.json()
    policy_id = policy_data["id"]
    assert policy_data["code"] == "POL-API-TEST-001"

    # 3. List Policies via GET /api/v1/policies
    res_list = auth_client.get("/api/v1/policies", headers=headers)
    assert res_list.status_code == 200
    items = res_list.json()["items"]
    assert any(p["id"] == policy_id for p in items)

    # 4. Get Policy by ID
    res_get = auth_client.get(f"/api/v1/policies/{policy_id}", headers=headers)
    assert res_get.status_code == 200
    assert res_get.json()["id"] == policy_id

    # 5. Get Versions
    res_versions = auth_client.get(f"/api/v1/policies/{policy_id}/versions", headers=headers)
    assert res_versions.status_code == 200
    assert len(res_versions.json()) >= 1

    # 6. Test Sandbox Endpoint
    res_test = auth_client.post(
        f"/api/v1/policies/{policy_id}/test",
        json={"sample_input": {"state": "BLOCKED"}},
        headers=headers,
    )
    assert res_test.status_code == 200
    test_data = res_test.json()
    assert test_data["result"]["allowed"] is False
    assert any("BLOCKED_STATE" in r for r in test_data["result"]["reason_codes"])
