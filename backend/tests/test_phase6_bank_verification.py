from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch
import httpx
import pytest
from app.adapters.bank_adapter import (
    BankVerificationMode,
    BankVerificationOutcome,
    BankVerificationPayload,
    BankVerificationResult,
    ConfigurableHttpBankProvider,
    SimulatedBankProvider,
)
from app.core.security import create_access_token
from app.models.fdr import FDRInstrument, FDRStatus, SourceVerificationStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck
from app.services.bank_verification_service import (
    INTEGRATION_PREREQUISITES,
    SUPPORTED_SCHEDULED_BANKS,
    BankVerificationService,
)


def _setup_fdr_and_officer(institution_factory, user_factory, db_session, inst_code="PH6-INST-01"):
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
        fdr_number=f"SBI-PH6-{inst_code}",
        principal_amount=Decimal("1000000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        beneficiary_name="AICTE New Delhi",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()
    return inst, officer, headers, fdr


# ============================================================================
# 1. Diagnostic Status & Integration Prerequisites Endpoint
# ============================================================================

def test_provider_diagnostic_status_endpoint(auth_client, user_factory, institution_factory, db_session):
    _, officer, headers, _ = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-STAT-01")

    res = auth_client.get("/api/v1/verifications/provider-status", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "provider_type" in data
    assert "mode" in data
    assert data["is_live"] is False  # Must NEVER falsely claim live connection
    assert len(data["supported_banks"]) >= 10
    assert "State Bank of India" in data["supported_banks"]
    assert "HDFC Bank" in data["supported_banks"]

    # Verify documented prerequisites for real integration
    prereqs = data["integration_prerequisites"]
    assert any("MoU" in p for p in prereqs)
    assert any("CBS" in p and "API endpoint" in p for p in prereqs)
    assert any("Sandbox credentials" in p for p in prereqs)
    assert any("Dual-control" in p for p in prereqs)


# ============================================================================
# 2. Simulated Verification Scenarios & Strict Financial Guardrails
# ============================================================================

def test_simulated_provider_match_financial_guardrail(auth_client, user_factory, institution_factory, db_session):
    """
    MATCH scenario:
    - Must be clearly labeled as SIMULATED.
    - is_confirmed must be False (simulation cannot legally confirm instruments).
    - source_verification_status becomes SIMULATED_MATCH, NOT SOURCE_CONFIRMED.
    - Instrument status must NOT transition to APPROVED or ACTIVE automatically.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-MATCH-01")

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MATCH"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["mode"] == "SIMULATED"
    assert "SIMULATED BANK API" in data["banner"]
    assert data["result"] == "MATCH_SIMULATED"
    assert data["is_confirmed"] is False

    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MATCH
    assert fdr.status == FDRStatus.SUBMITTED  # No automated state bypass


def test_simulated_provider_mismatch_creates_critical_discrepancy(auth_client, user_factory, institution_factory, db_session):
    """
    MISMATCH scenario:
    - Creates or updates a CRITICAL discrepancy for principal_amount.
    - source_verification_status becomes SIMULATED_MISMATCH.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-MIS-01")

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MISMATCH"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["result"] == "MISMATCH_SIMULATED"
    assert data["is_confirmed"] is False

    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MISMATCH

    disc = db_session.query(Discrepancy).filter(
        Discrepancy.fdr_id == fdr.id,
        Discrepancy.field_name == "principal_amount",
        Discrepancy.status == DiscrepancyStatus.OPEN,
    ).first()
    assert disc is not None
    assert disc.severity == "CRITICAL"
    assert disc.submitted_value == "1000000.00"


def test_simulated_provider_expired_instrument_discrepancy(auth_client, user_factory, institution_factory, db_session):
    """
    EXPIRED scenario:
    - Creates a CRITICAL discrepancy for lifecycle_status indicating liquidation/maturity.
    - source_verification_status becomes SIMULATED_MISMATCH.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-EXP-01")

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "EXPIRED"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["result"] == "EXPIRED_SIMULATED"
    assert data["is_confirmed"] is False

    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MISMATCH

    disc = db_session.query(Discrepancy).filter(
        Discrepancy.fdr_id == fdr.id,
        Discrepancy.field_name == "lifecycle_status",
        Discrepancy.status == DiscrepancyStatus.OPEN,
    ).first()
    assert disc is not None
    assert disc.extracted_value == "LIQUIDATED_AT_BANK"


# ============================================================================
# 3. Provider Unavailability, Timeout, and Rate Limiting
# ============================================================================

def test_bank_unavailable_never_confirms(auth_client, user_factory, institution_factory, db_session):
    """
    MANDATORY INVARIANT:
    An unavailable or failed bank verification MUST NEVER be treated as a successful verification.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-UNAVAIL-01")

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "UNAVAILABLE"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()

    assert data["result"] == "SERVICE_UNAVAILABLE_SIMULATED"
    assert data["is_confirmed"] is False
    assert data["status_code"] == 503
    assert data["error_code"] == "GATEWAY_UNAVAILABLE"

    db_session.refresh(fdr)
    # Crucial safety check: status must NOT be SOURCE_CONFIRMED
    assert fdr.source_verification_status == SourceVerificationStatus.SOURCE_UNAVAILABLE
    assert fdr.source_verification_status != SourceVerificationStatus.SOURCE_CONFIRMED
    assert fdr.status == FDRStatus.SUBMITTED


def test_simulated_provider_timeout_and_rate_limit(auth_client, user_factory, institution_factory, db_session):
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-TIME-01")

    # 1. Timeout scenario
    res_to = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "TIMEOUT"},
        headers=headers,
    )
    assert res_to.status_code == 200
    data_to = res_to.json()
    assert data_to["result"] == "TIMEOUT_SIMULATED"
    assert data_to["status_code"] == 504
    assert data_to["error_code"] == "GATEWAY_TIMEOUT"
    assert data_to["is_confirmed"] is False

    # 2. Rate Limited scenario
    res_rl = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "RATE_LIMITED"},
        headers=headers,
    )
    assert res_rl.status_code == 200
    data_rl = res_rl.json()
    assert data_rl["result"] == "RATE_LIMITED_SIMULATED"
    assert data_rl["status_code"] == 429
    assert data_rl["error_code"] == "RATE_LIMIT_EXCEEDED"
    assert data_rl["is_confirmed"] is False


# ============================================================================
# 4. ConfigurableHttpBankProvider Unit Contract & Failure Safety
# ============================================================================

def test_configurable_http_provider_unconfigured():
    """
    When no base URL or credentials are configured, the provider must fail safely
    with clear error messages and guidance, without raising unhandled exceptions.
    """
    provider = ConfigurableHttpBankProvider(base_url="", api_key=None, client_id=None)
    health = provider.check_health()
    assert health["status"] == "UNCONFIGURED"

    payload = BankVerificationPayload(
        fdr_id="00000000-0000-0000-0000-000000000001",
        bank_name="Canara Bank",
        fdr_number="CNR-9999",
        principal_amount=Decimal("500000.00"),
        issue_date="2026-01-01",
        maturity_date="2031-01-01",
        beneficiary_name="AICTE",
        request_id="REQ-TEST-UNCONFIGURED",
    )
    result = provider.verify(payload)

    assert result.outcome == BankVerificationOutcome.UNAVAILABLE
    assert result.error_code == "PROVIDER_NOT_CONFIGURED"
    assert result.is_confirmed is False
    assert result.status_code == 503
    assert "requires" in result.sanitized_summary


def test_configurable_http_provider_network_and_timeout_safety():
    """
    Simulates gateway connection error, socket timeout, 429 throttling, and 401 unauthorized.
    Verifies they map safely into standardized error outcomes.
    """
    provider = ConfigurableHttpBankProvider(
        base_url="https://cbs.bank.example.gov.in",
        api_key="test-secret-key-12345",
        timeout_seconds=5,
    )

    payload = BankVerificationPayload(
        fdr_id="00000000-0000-0000-0000-000000000002",
        bank_name="Punjab National Bank",
        fdr_number="PNB-7788",
        principal_amount=Decimal("2000000.00"),
        issue_date="2026-02-01",
        maturity_date="2031-02-01",
        beneficiary_name="AICTE",
        request_id="REQ-TEST-FAILURES",
    )

    # 1. TimeoutException
    with patch("httpx.Client.post", side_effect=httpx.TimeoutException("Read timed out")):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.TIMEOUT
        assert res.result_code == "GATEWAY_TIMEOUT"
        assert res.status_code == 504
        assert res.is_confirmed is False

    # 2. ConnectError
    with patch("httpx.Client.post", side_effect=httpx.ConnectError("Connection refused")):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.UNAVAILABLE
        assert res.result_code == "NETWORK_FAILURE"
        assert res.status_code == 503
        assert res.is_confirmed is False

    # 3. HTTP 429 Rate Limited
    mock_429 = MagicMock()
    mock_429.status_code = 429
    mock_429.headers = {"Retry-After": "30"}
    with patch("httpx.Client.post", return_value=mock_429):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.RATE_LIMITED
        assert res.status_code == 429
        assert res.is_confirmed is False

    # 4. HTTP 401 Unauthorized
    mock_401 = MagicMock()
    mock_401.status_code = 401
    with patch("httpx.Client.post", return_value=mock_401):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.UNAUTHORIZED
        assert res.status_code == 401
        assert res.is_confirmed is False

    # 5. HTTP 500 Server Error
    mock_500 = MagicMock()
    mock_500.status_code = 500
    with patch("httpx.Client.post", return_value=mock_500):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.UNAVAILABLE
        assert res.status_code == 500
        assert res.is_confirmed is False


def test_configurable_http_provider_malformed_response():
    """
    Tests handling of non-JSON response and unexpected JSON schema.
    """
    provider = ConfigurableHttpBankProvider(
        base_url="https://cbs.bank.example.gov.in",
        api_key="test-api-key",
    )
    payload = BankVerificationPayload(
        fdr_id="00000000-0000-0000-0000-000000000003",
        bank_name="Bank of Baroda",
        fdr_number="BOB-1234",
        principal_amount=Decimal("750000.00"),
        issue_date="2026-03-01",
        maturity_date="2031-03-01",
        beneficiary_name="AICTE",
        request_id="REQ-TEST-MALFORMED",
    )

    # 1. Non-JSON response
    mock_resp_invalid_json = MagicMock()
    mock_resp_invalid_json.status_code = 200
    mock_resp_invalid_json.json.side_effect = ValueError("Invalid JSON")
    with patch("httpx.Client.post", return_value=mock_resp_invalid_json):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.SCHEMA_ERROR
        assert res.result_code == "MALFORMED_BANK_RESPONSE"
        assert res.is_confirmed is False

    # 2. Unexpected outcome string
    mock_resp_unknown_outcome = MagicMock()
    mock_resp_unknown_outcome.status_code = 200
    mock_resp_unknown_outcome.json.return_value = {"outcome": "UNRECOGNIZED_STATUS_123"}
    with patch("httpx.Client.post", return_value=mock_resp_unknown_outcome):
        res = provider.verify(payload)
        assert res.outcome == BankVerificationOutcome.SCHEMA_ERROR
        assert res.result_code == "UNEXPECTED_BANK_OUTCOME"
        assert res.is_confirmed is False


def test_authorized_sandbox_confirmation_flow(auth_client, user_factory, institution_factory, db_session):
    """
    Tests legitimate confirmation from an authorized SANDBOX provider.
    FDR source_verification_status should properly become SOURCE_CONFIRMED.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-SANDBOX-01")

    mock_result = BankVerificationResult(
        request_id="BNK-SANDBOX-12345",
        provider="Http-Bank-Gateway",
        mode=BankVerificationMode.SANDBOX,
        banner=None,
        outcome=BankVerificationOutcome.CONFIRMED,
        result_code="SOURCE_CONFIRMED",
        status_code=200,
        is_confirmed=True,
        cbs_reference_id="CBS-SANDBOX-REF-8877",
        sanitized_summary={
            "status": "SOURCE_CONFIRMED",
            "cbs_reference_id": "CBS-SANDBOX-REF-8877",
            "bank_name": "State Bank of India",
            "message": "Authorized sandbox confirmed instrument.",
        },
    )

    with patch.object(ConfigurableHttpBankProvider, "verify", return_value=mock_result):
        res = auth_client.post(
            f"/api/v1/fdrs/{fdr.id}/verify",
            json={"provider_override": "SANDBOX"},
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()

        assert data["mode"] == "SANDBOX"
        assert data["is_confirmed"] is True
        assert data["result"] == "SOURCE_CONFIRMED"

        db_session.refresh(fdr)
        assert fdr.source_verification_status == SourceVerificationStatus.SOURCE_CONFIRMED


# ============================================================================
# 5. Idempotency & Repeated Requests
# ============================================================================

def test_bank_verification_idempotency_no_duplicate_discrepancies(auth_client, user_factory, institution_factory, db_session):
    """
    Repeated verification checks on the same instrument:
    - Must update existing OPEN discrepancy rather than creating duplicates.
    - Preserves audit and check history accurately.
    """
    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-IDEM-01")

    # Run MISMATCH verification check 1
    res1 = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MISMATCH"},
        headers=headers,
    )
    assert res1.status_code == 200

    # Run MISMATCH verification check 2
    res2 = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MISMATCH"},
        headers=headers,
    )
    assert res2.status_code == 200

    # Verify only 1 open discrepancy exists
    discrepancies = db_session.query(Discrepancy).filter(
        Discrepancy.fdr_id == fdr.id,
        Discrepancy.field_name == "principal_amount",
        Discrepancy.status == DiscrepancyStatus.OPEN,
    ).all()
    assert len(discrepancies) == 1

    # Verify checks table contains both check records
    checks = db_session.query(VerificationCheck).filter(
        VerificationCheck.fdr_id == fdr.id
    ).all()
    assert len(checks) >= 2


# ============================================================================
# 6. Authorization & RBAC & Institution Scope
# ============================================================================

def test_bank_verification_rbac_and_institution_isolation(auth_client, user_factory, institution_factory, db_session):
    inst1 = institution_factory(code="PH6-SCOPE-01")
    inst2 = institution_factory(code="PH6-SCOPE-02")

    # Institution staff (unauthorized for verification execution)
    staff = user_factory(email="staff@inst1.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst1.id)
    staff_token = create_access_token(subject=str(staff.id), role=staff.role)

    # Institution staff from another institution
    staff_inst2 = user_factory(email="staff@inst2.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst2.id)
    staff_inst2_token = create_access_token(subject=str(staff_inst2.id), role=staff_inst2.role)

    fdr = FDRInstrument(
        reference_number="REF-SCOPE-FDR-001",
        institution_id=inst1.id,
        bank_name="Axis Bank",
        fdr_number="AXIS-SCOPE-01",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        beneficiary_name="AICTE",
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    # 1. Staff is rejected by RBAC on verification trigger (403)
    res_staff = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MATCH"},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert res_staff.status_code == 403

    # 2. Cross-institution staff is blocked from accessing FDR checks by enforce_institution_scope (403)
    res_cross = auth_client.get(
        f"/api/v1/fdrs/{fdr.id}/verifications",
        headers={"Authorization": f"Bearer {staff_inst2_token}"},
    )
    assert res_cross.status_code == 403


# ============================================================================
# 7. Audit Logging & Sanitization (Zero Secret Leakage)
# ============================================================================

def test_sanitized_audit_logging_no_secrets(auth_client, user_factory, institution_factory, db_session):
    """
    Verifies audit events record provider provenance, outcome, and timestamps,
    while NEVER storing secret API keys, authorization headers, or private credentials.
    """
    from app.models.audit import AuditEvent

    _, _, headers, fdr = _setup_fdr_and_officer(institution_factory, user_factory, db_session, "PH6-AUDIT-01")

    res = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify",
        json={"scenario": "MATCH"},
        headers=headers,
    )
    assert res.status_code == 200

    audit_event = db_session.query(AuditEvent).filter(
        AuditEvent.target_id == str(fdr.id),
        AuditEvent.action == "BANK_VERIFICATION_CHECK_EXECUTED",
    ).order_by(AuditEvent.created_at.desc()).first()

    assert audit_event is not None
    meta = audit_event.event_metadata

    # Check safe fields exist
    assert "provider" in meta
    assert "mode" in meta
    assert "result" in meta
    assert "is_confirmed" in meta

    # Check secrets are absent
    meta_str = str(meta).lower()
    assert "api_key" not in meta_str
    assert "client_secret" not in meta_str
    assert "password" not in meta_str
    assert "authorization" not in meta_str
