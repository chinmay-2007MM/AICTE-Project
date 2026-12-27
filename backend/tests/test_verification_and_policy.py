from datetime import date
from decimal import Decimal
import pytest
from app.core.security import create_access_token
from app.models.fdr import DocumentReviewStatus, FDRDocument, FDRInstrument, FDRStatus, SourceVerificationStatus
from app.models.user import UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus


def test_simulated_bank_verification_scenarios(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="BANK-INST-01")
    officer = user_factory(email="officer@aicte.gov.in", role=UserRole.VERIFICATION_OFFICER)
    token = create_access_token(subject=str(officer.id), role=officer.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-BANK-TEST-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-VERIF-101",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.SUBMITTED,
    )
    db_session.add(fdr)
    db_session.flush()

    # 1. MATCH scenario
    res_match = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify/simulate",
        json={"scenario": "MATCH"},
        headers=headers,
    )
    assert res_match.status_code == 200
    data_match = res_match.json()
    assert data_match["mode"] == "SIMULATED"
    assert "SIMULATED BANK API — SYNTHETIC DATA" in data_match["banner"]
    assert data_match["result"] == "MATCH_SIMULATED"
    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MATCH

    # 2. MISMATCH scenario
    res_mismatch = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify/simulate",
        json={"scenario": "MISMATCH"},
        headers=headers,
    )
    assert res_mismatch.status_code == 200
    data_mismatch = res_mismatch.json()
    assert data_mismatch["result"] == "MISMATCH_SIMULATED"
    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SIMULATED_MISMATCH
    assert any(d.field_name == "principal_amount" for d in fdr.discrepancies)

    # 3. UNAVAILABLE scenario
    res_unavail = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/verify/simulate",
        json={"scenario": "UNAVAILABLE"},
        headers=headers,
    )
    assert res_unavail.status_code == 200
    assert res_unavail.json()["result"] == "SERVICE_UNAVAILABLE_SIMULATED"
    db_session.refresh(fdr)
    assert fdr.source_verification_status == SourceVerificationStatus.SOURCE_UNAVAILABLE


def test_resolve_discrepancy(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="DISC-INST-01")
    officer = user_factory(email="officer@aicte-audit.gov.in", role=UserRole.VERIFICATION_OFFICER)
    token = create_access_token(subject=str(officer.id), role=officer.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-DISC-01",
        institution_id=inst.id,
        bank_name="Canara Bank",
        fdr_number="CAN-1234",
        principal_amount=Decimal("200000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2029, 1, 1),
    )
    db_session.add(fdr)
    db_session.flush()

    disc = Discrepancy(
        fdr_id=fdr.id,
        field_name="fdr_number",
        submitted_value="CAN-1234",
        extracted_value="CAN-1234-A",
        severity="WARNING",
        status=DiscrepancyStatus.OPEN,
    )
    db_session.add(disc)
    db_session.flush()

    res = auth_client.post(
        f"/api/v1/discrepancies/{disc.id}/resolve",
        json={"action": "WAIVE", "resolution_note": "Verified with bank branch manager: suffix A denotes renewal."},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "WAIVED_WITH_REASON"
    assert "Verified with bank branch manager" in data["resolution_note"]


def test_release_workflow_separation_of_duties_and_policy(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="REL-INST-01")
    staff = user_factory(email="staff@rel.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    officer = user_factory(email="approver@aicte.gov.in", role=UserRole.APPROVAL_OFFICER)

    staff_token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    officer_token = create_access_token(subject=str(officer.id), role=officer.role)

    # Create ACTIVE FDR
    fdr = FDRInstrument(
        reference_number="REF-REL-01",
        institution_id=inst.id,
        bank_name="HDFC Bank",
        fdr_number="HDFC-REL-500",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # Attach verified document so supporting document prerequisite is satisfied
    doc = FDRDocument(
        fdr_id=fdr.id,
        document_name="fdr_certificate.pdf",
        document_type="FDR_RECEIPT",
        is_verified=True,
    )
    db_session.add(doc)
    db_session.flush()

    # 1. Staff submits release request
    res_sub = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/release-requests",
        json={"reason": "Moratorium period ended, college closure approved by AICTE."},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert res_sub.status_code == 201
    req_id = res_sub.json()["id"]

    # 2. Officer moves to UNDER_REVIEW
    res_rev = auth_client.post(
        f"/api/v1/release-requests/{req_id}/review",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["status"] == "UNDER_REVIEW"

    # 3. Add an open critical discrepancy to test policy rejection
    disc = Discrepancy(
        fdr_id=fdr.id,
        field_name="principal_amount",
        submitted_value="500000.00",
        extracted_value="400000.00",
        severity="CRITICAL",
        status=DiscrepancyStatus.OPEN,
    )
    db_session.add(disc)
    db_session.flush()

    # Officer attempts to approve while critical discrepancy is open -> Blocked by Policy
    res_blocked = auth_client.post(
        f"/api/v1/release-requests/{req_id}/decision",
        json={"decision": "APPROVED", "reason_text": "Approved upon review"},
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_blocked.status_code == 400
    assert "CRITICAL_DISCREPANCIES_UNRESOLVED" in str(res_blocked.json())

    # Resolve discrepancy
    disc.status = DiscrepancyStatus.RESOLVED
    disc.resolution_note = "Resolved after receipt re-verification."
    db_session.flush()

    # 4. Officer approves request
    res_app = auth_client.post(
        f"/api/v1/release-requests/{req_id}/decision",
        json={"decision": "APPROVED", "reason_text": "Clearances complete and verified."},
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_app.status_code == 200
    assert res_app.json()["status"] == "APPROVED"

    # 5. Complete release with discharge evidence
    res_comp = auth_client.post(
        f"/api/v1/release-requests/{req_id}/complete",
        json={"discharge_evidence": "HDFC-DISCHARGE-REF-99887766"},
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_comp.status_code == 200
    assert res_comp.json()["status"] == "COMPLETED"

    # Verify FDR status is now RELEASED
    db_session.refresh(fdr)
    assert fdr.status == FDRStatus.RELEASED
