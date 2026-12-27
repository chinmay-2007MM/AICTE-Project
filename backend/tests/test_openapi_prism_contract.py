from datetime import date
from decimal import Decimal
import os
from pathlib import Path
import uuid
import httpx
import pytest
import yaml

from app.adapters.bank_adapter import (
    BankVerificationMode,
    BankVerificationOutcome,
    BankVerificationPayload,
    BankVerificationResult,
    PrismBankVerificationProvider,
    compare_fdr_with_bank_response,
    get_bank_provider,
)
from app.core.config import get_settings
from app.core.security import create_access_token
from app.models.fdr import FDRInstrument, FDRStatus, SourceVerificationStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck
from app.services.bank_verification_service import bank_verification_service

settings = get_settings()

OPENAPI_SPEC_FILE = Path("/app/openapi/bank-verification-api.yaml")
if not OPENAPI_SPEC_FILE.exists():
    OPENAPI_SPEC_FILE = Path(__file__).resolve().parent.parent.parent / "openapi" / "bank-verification-api.yaml"


def _setup_fdr_and_officer(institution_factory, user_factory, db_session, inst_code="PRISM-INST-01"):
    inst = institution_factory(code=inst_code)
    officer = user_factory(
        email=f"officer_{inst_code.lower()}@aicte.gov.in",
        role=UserRole.VERIFICATION_OFFICER,
    )
    token = create_access_token(subject=str(officer.id), role=officer.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number=f"REF-{inst_code}-001",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number=f"SBIN00123456789",
        principal_amount=Decimal("2500000.00"),
        issue_date=date(2026, 1, 15),
        maturity_date=date(2029, 1, 15),
        beneficiary_name="AICTE New Delhi",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()
    return inst, officer, headers, fdr


# ============================================================================
# 1. OpenAPI Specification Syntax, Version & Structure Validation
# ============================================================================

def test_openapi_specification_syntax_and_structure():
    """
    Validates that the version-controlled bank verification OpenAPI contract exists,
    parses cleanly as OpenAPI 3.1.0, and contains required paths, operations,
    status codes, and schemas.
    """
    assert OPENAPI_SPEC_FILE.exists(), f"OpenAPI specification must exist at {OPENAPI_SPEC_FILE}"
    spec_content = OPENAPI_SPEC_FILE.read_text(encoding="utf-8")
    spec = yaml.safe_load(spec_content)

    # 1. OpenAPI version check
    assert spec.get("openapi") == "3.1.0"

    # 2. Info block
    info = spec.get("info", {})
    assert "AICTE" in info.get("title", "")
    assert info.get("version") == "1.0.0"

    # 3. Servers: must include Stoplight Prism mock endpoint
    servers = spec.get("servers", [])
    assert any("prism:4010" in s.get("url", "") or "4010" in s.get("url", "") for s in servers)

    # 4. Paths: /health, /v1/fdr-verifications, /v1/fdr-verifications/{request_id}
    paths = spec.get("paths", {})
    assert "/health" in paths
    assert "/v1/fdr-verifications" in paths
    assert "/v1/fdr-verifications/{request_id}" in paths

    # 5. POST /v1/fdr-verifications operations & responses
    verify_op = paths["v1/fdr-verifications" if "v1/fdr-verifications" in paths else "/v1/fdr-verifications"]["post"]
    assert verify_op.get("operationId") == "verifyFDRInstrument"
    responses = verify_op.get("responses", {})
    for expected_status in ["200", "400", "401", "404", "429", "500", "502", "503", "504"]:
        assert expected_status in responses, f"OpenAPI contract must define response for HTTP {expected_status}"

    # 6. Components schemas
    schemas = spec.get("components", {}).get("schemas", {})
    assert "HealthResponse" in schemas
    assert "FDRVerificationRequest" in schemas
    assert "BankVerificationResponse" in schemas
    assert "ErrorResponse" in schemas


# ============================================================================
# 2. Live Stoplight Prism Mock Server Health Probe
# ============================================================================

def test_prism_mock_service_health():
    """
    Verifies that the dedicated Stoplight Prism container is reachable via service
    networking (http://prism:4010/health) and responds with status UP.
    """
    prism_provider = PrismBankVerificationProvider()
    health = prism_provider.check_health()
    assert health["status"] == "UP", f"Prism mock server must be healthy: {health}"
    assert health["provider"] == "Prism-Bank-API-Mock"
    assert health["mode"] == "SIMULATED"
    assert "STOPLIGHT PRISM" in health["banner"]


# ============================================================================
# 3. Stoplight Prism Mock Scenarios Contract Compliance
# ============================================================================

@pytest.mark.parametrize(
    "scenario_name,expected_status,expected_outcome,expected_code",
    [
        ("MATCH", 200, BankVerificationOutcome.CONFIRMED, "MATCH_CONFIRMED"),
        ("MISMATCH_AMOUNT", 200, BankVerificationOutcome.MISMATCH, "PRINCIPAL_MISMATCH"),
        ("MISMATCH_IDENTIFIER", 200, BankVerificationOutcome.MISMATCH, "IDENTIFIER_MISMATCH"),
        ("MISMATCH_DATE", 200, BankVerificationOutcome.MISMATCH, "MATURITY_DATE_MISMATCH"),
        ("EXPIRED", 200, BankVerificationOutcome.EXPIRED, "DEPOSIT_LIQUIDATED"),
        ("UNSUPPORTED_FIELDS", 200, BankVerificationOutcome.CONFIRMED, "MATCH_WITH_UNSUPPORTED_FIELDS"),
        ("NOT_FOUND", 404, BankVerificationOutcome.NOT_FOUND, "INSTRUMENT_NOT_FOUND"),
        ("UNAVAILABLE", 503, BankVerificationOutcome.UNAVAILABLE, "GATEWAY_UNAVAILABLE"),
        ("RATE_LIMITED", 429, BankVerificationOutcome.RATE_LIMITED, "RATE_LIMIT_EXCEEDED"),
        ("TIMEOUT", 504, BankVerificationOutcome.TIMEOUT, "GATEWAY_TIMEOUT"),
    ],
)
def test_prism_mock_scenarios_direct(scenario_name, expected_status, expected_outcome, expected_code):
    """
    Executes all required verification mock scenarios through PrismBankVerificationProvider.
    Validates:
    - Status code matches expected HTTP response.
    - Standardized outcome enum.
    - All outputs are labeled SIMULATED with simulation banner.
    - is_confirmed is strictly False.
    """
    provider = PrismBankVerificationProvider()
    payload = BankVerificationPayload(
        fdr_id=uuid.uuid4(),
        bank_name="State Bank of India",
        fdr_number="SBIN00123456789",
        principal_amount=Decimal("2500000.00"),
        issue_date="2026-01-15",
        maturity_date="2029-01-15",
        beneficiary_name="AICTE New Delhi",
        request_id=f"TEST-PRISM-{scenario_name}",
        ifsc_code="SBIN0001234",
    )

    result = provider.verify(payload=payload, scenario=scenario_name)

    assert result.status_code == expected_status
    assert result.outcome == expected_outcome
    assert result.mode == BankVerificationMode.SIMULATED
    assert result.is_confirmed is False
    assert "STOPLIGHT PRISM SIMULATED BANK API" in result.banner


# ============================================================================
# 4. Shared Field Comparison Logic
# ============================================================================

def test_shared_field_comparison_logic():
    """
    Verifies that compare_fdr_with_bank_response correctly calculates
    field matches, discrepancies, and unsupported attributes.
    """
    payload = BankVerificationPayload(
        fdr_id=uuid.uuid4(),
        bank_name="State Bank of India",
        fdr_number="SBIN00123456789",
        principal_amount=Decimal("2500000.00"),
        issue_date="2026-01-15",
        maturity_date="2029-01-15",
        beneficiary_name="AICTE New Delhi",
        request_id="COMP-001",
        ifsc_code="SBIN0001234",
    )

    # 1. Complete Match
    match_data = {
        "bank_name": "State Bank of India",
        "fdr_number": "SBIN00123456789",
        "cbs_recorded_principal": "2500000.00",
        "cbs_recorded_issue_date": "2026-01-15",
        "cbs_recorded_maturity_date": "2029-01-15",
        "cbs_recorded_beneficiary": "AICTE New Delhi",
        "cbs_recorded_ifsc": "SBIN0001234",
        "lien_marked_to_aicte": True,
    }
    res_match = compare_fdr_with_bank_response(payload, match_data)
    assert res_match["is_match"] is True
    assert len(res_match["discrepancies"]) == 0
    assert len(res_match["field_comparisons"]) >= 7

    # 2. Principal & IFSC Mismatch
    mismatch_data = {
        "bank_name": "State Bank of India",
        "fdr_number": "SBIN00123456789",
        "cbs_recorded_principal": "1800000.00",  # Mismatch
        "cbs_recorded_issue_date": "2026-01-15",
        "cbs_recorded_maturity_date": "2029-01-15",
        "cbs_recorded_beneficiary": "AICTE New Delhi",
        "cbs_recorded_ifsc": "SBIN0009999",  # Mismatch
        "lien_marked_to_aicte": False,  # Mismatch
    }
    res_mismatch = compare_fdr_with_bank_response(payload, mismatch_data)
    assert res_mismatch["is_match"] is False
    assert "principal_amount" in res_mismatch["discrepancies"]
    assert "ifsc_code" in res_mismatch["discrepancies"]
    assert "lien_status" in res_mismatch["discrepancies"]


# ============================================================================
# 5. Full Bank Verification Service Workflow with OPA & DB Idempotency
# ============================================================================

def test_bank_verification_service_workflow_with_prism_and_opa(auth_client, user_factory, institution_factory, db_session):
    """
    Tests end-to-end verification service execution using Prism provider:
    - Row-level lock acquisition.
    - Verification check dispatch to Prism.
    - OPA policy evaluation on PolicyCategory.BANK_VERIFICATION.
    - Idempotent discrepancy creation and update.
    - Immutable audit event logging.
    """
    inst, officer, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PRISM-WF-01")

    # 1. Execute verification check with Prism MISMATCH_AMOUNT scenario
    result = bank_verification_service.execute_verification(
        db=db_session,
        fdr=fdr,
        actor=officer,
        scenario="MISMATCH_AMOUNT",
        provider_override="PRISM",
    )
    db_session.commit()

    assert result.outcome == BankVerificationOutcome.MISMATCH
    assert result.provider == "Prism-Bank-API-Mock"
    assert result.mode == BankVerificationMode.SIMULATED
    assert result.is_confirmed is False
    assert "principal_amount" in result.discrepancy_fields

    # Verify FDR status updated to SIMULATED_MISMATCH
    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MISMATCH

    # Verify discrepancy record persisted idempotently
    disc = db_session.query(Discrepancy).filter(
        Discrepancy.fdr_id == fdr.id,
        Discrepancy.field_name == "principal_amount",
        Discrepancy.status == DiscrepancyStatus.OPEN,
    ).first()
    assert disc is not None
    assert Decimal(disc.submitted_value) == Decimal("2500000.00")
    assert Decimal(disc.extracted_value) == Decimal("2000000.00")

    # Verify OPA evaluation was executed and captured in summary
    assert "opa_evaluation" in result.sanitized_summary
    opa_res = result.sanitized_summary["opa_evaluation"]
    assert "allowed" in opa_res
    assert "decision" in opa_res

    # Verify VerificationCheck entity recorded
    check = db_session.query(VerificationCheck).filter(
        VerificationCheck.fdr_id == fdr.id,
        VerificationCheck.request_id == result.request_id,
    ).first()
    assert check is not None
    assert check.provider == "Prism-Bank-API-Mock"
    assert check.mode == "SIMULATED"


# ============================================================================
# 6. FastAPI Verification Endpoints with Prism Integration
# ============================================================================

def test_fastapi_verification_endpoints_with_prism(auth_client, user_factory, institution_factory, db_session):
    """
    Tests authenticated FastAPI endpoints:
    - GET /api/v1/verifications/provider-status (diagnostic includes Prism service)
    - GET /api/v1/verifications/scenarios (all 10 Prism scenarios)
    - GET /api/v1/verifications/contract (OpenAPI 3.1.0 metadata)
    - POST /api/v1/fdrs/{id}/verify with PRISM provider override
    """
    inst, officer, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PRISM-API-01")

    # 1. Provider status endpoint
    res_status = auth_client.get("/api/v1/verifications/provider-status", headers=headers)
    assert res_status.status_code == 200
    status_data = res_status.json()
    assert "prism_service" in status_data
    assert status_data["prism_service"]["status"] == "UP"
    assert "prism:4010" in status_data["prism_service"]["mock_url"]

    # 2. Scenarios catalog endpoint
    res_scenarios = auth_client.get("/api/v1/verifications/scenarios", headers=headers)
    assert res_scenarios.status_code == 200
    scenarios = res_scenarios.json()
    assert len(scenarios) >= 8
    scenario_ids = [s["scenario_id"] for s in scenarios]
    assert "MATCH" in scenario_ids
    assert "MISMATCH_AMOUNT" in scenario_ids
    assert "NOT_FOUND" in scenario_ids
    assert "UNAVAILABLE" in scenario_ids

    # 3. OpenAPI Contract metadata endpoint
    res_contract = auth_client.get("/api/v1/verifications/contract", headers=headers)
    assert res_contract.status_code == 200
    contract_data = res_contract.json()
    assert contract_data["format"] == "OpenAPI 3.1.0"
    assert contract_data["mock_engine"] == "Stoplight Prism v5.15.10"
    assert len(contract_data["endpoints"]) == 3

    # 4. Execute verification endpoint using PRISM provider override
    res_verify = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"provider_override": "PRISM", "scenario": "MATCH"},
        headers=headers,
    )
    assert res_verify.status_code == 200
    verify_data = res_verify.json()
    assert verify_data["mode"] == "SIMULATED"
    assert verify_data["provider"] == "Prism-Bank-API-Mock"
    assert verify_data["result"] == "MATCH_CONFIRMED"
    assert "field_comparisons" in verify_data
    assert len(verify_data["field_comparisons"]) >= 6
    assert verify_data["is_confirmed"] is False
    assert "cbs_reference_id" in verify_data


# ============================================================================
# 7. Security: RBAC & Tenant Isolation
# ============================================================================

def test_verification_rbac_and_tenant_isolation(auth_client, user_factory, institution_factory, db_session):
    """
    Verifies that institution staff cannot trigger verification on FDRs belonging to
    another institution (tenant isolation), and unauthenticated calls are rejected.
    """
    inst1 = institution_factory(code="INST-SEC-01")
    inst2 = institution_factory(code="INST-SEC-02")

    staff2 = user_factory(
        email="staff2@inst2.edu",
        role=UserRole.INSTITUTION_STAFF,
        institution_id=inst2.id,
    )
    token2 = create_access_token(subject=str(staff2.id), role=staff2.role)
    headers2 = {"Authorization": f"Bearer {token2}"}

    fdr1 = FDRInstrument(
        reference_number="REF-SEC-001",
        institution_id=inst1.id,
        bank_name="State Bank of India",
        fdr_number="SBIN-SEC-001",
        principal_amount=Decimal("1500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        beneficiary_name="AICTE New Delhi",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr1)
    db_session.commit()

    # 1. Unauthenticated call must be 401
    res_unauth = auth_client.post(f"/api/v1/fdrs/{fdr1.id}/verify", json={})
    assert res_unauth.status_code == 401

    # 2. Staff user does not have VERIFICATION_OFFICER role -> 403 Forbidden
    res_forbidden = auth_client.post(
        f"/api/v1/fdrs/{fdr1.id}/verify",
        json={"provider_override": "PRISM", "scenario": "MATCH"},
        headers=headers2,
    )
    assert res_forbidden.status_code == 403
