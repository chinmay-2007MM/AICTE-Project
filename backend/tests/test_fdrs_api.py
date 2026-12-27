from datetime import date, timedelta
from decimal import Decimal
import pytest
from app.core.security import create_access_token
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.user import UserRole


def test_fdr_validation_endpoint(auth_client, user_factory, institution_factory):
    inst = institution_factory(code="VAL-INST-01")
    user = user_factory(email="staff@val.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    today = date(2026, 6, 1)

    # 1. Invalid date order (maturity before issue)
    invalid_dates_req = {
        "reference_number": "REF-VAL-01",
        "bank_name": "Canara Bank",
        "amount": "500000.00",
        "issue_date": today.isoformat(),
        "maturity_date": (today - timedelta(days=1)).isoformat(),
        "institution_id": str(inst.id),
        "document_ids": [],
    }
    res = auth_client.post("/api/v1/fdrs/validate", json=invalid_dates_req, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["outcome"] == "INVALID"
    assert any("Maturity date must be on or after" in err for err in data["errors"])

    # 2. Valid dates but no documents attached -> outcome: NEEDS_REVIEW
    valid_req = {
        "reference_number": "REF-VAL-02",
        "bank_name": "State Bank of India",
        "amount": "250000.00",
        "issue_date": today.isoformat(),
        "maturity_date": (today + timedelta(days=365)).isoformat(),
        "institution_id": str(inst.id),
        "document_ids": [],
    }
    res = auth_client.post("/api/v1/fdrs/validate", json=valid_req, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["outcome"] == "NEEDS_REVIEW"
    assert len(data["warnings"]) > 0


def test_create_fdr_and_duplicate_prevention(auth_client, user_factory, institution_factory):
    inst = institution_factory(code="DUP-INST-01")
    user = user_factory(email="staff@dup.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    today = date(2026, 1, 1)
    maturity = today + timedelta(days=365 * 3)

    fdr_payload = {
        "reference_number": "FDR-DUP-TEST-01",
        "institution_id": str(inst.id),
        "bank_name": "Punjab National Bank",
        "branch_name": "Sector 14 Branch",
        "fdr_number": "PNB-CERT-7788",
        "principal_amount": "300000.00",
        "currency": "INR",
        "issue_date": today.isoformat(),
        "maturity_date": maturity.isoformat(),
        "interest_rate": "7.10",
        "beneficiary_name": "Member Secretary, AICTE",
    }

    # 1. First creation: PNB with cert 7788
    res1 = auth_client.post("/api/v1/fdrs", json=fdr_payload, headers=headers)
    assert res1.status_code == 201
    fdr_data = res1.json()
    assert fdr_data["fdr_number"] == "PNB-CERT-7788"
    assert fdr_data["status"] == "DRAFT"

    # 2. Attempt duplicate: SAME bank (Punjab National Bank) with SAME cert 7788 -> 409 Conflict
    fdr_dup_payload = dict(fdr_payload)
    fdr_dup_payload["reference_number"] = "FDR-DUP-TEST-02"  # distinct internal ref
    res2 = auth_client.post("/api/v1/fdrs", json=fdr_dup_payload, headers=headers)
    assert res2.status_code == 409
    assert "already registered" in res2.json()["detail"]

    # 3. DIFFERENT bank (State Bank of India) with SAME cert 7788 -> MUST SUCCEED
    fdr_diff_bank = dict(fdr_payload)
    fdr_diff_bank["reference_number"] = "FDR-DIFF-BANK-03"
    fdr_diff_bank["bank_name"] = "State Bank of India"
    res3 = auth_client.post("/api/v1/fdrs", json=fdr_diff_bank, headers=headers)
    assert res3.status_code == 201
    assert res3.json()["bank_name"] == "State Bank of India"


def test_cross_institution_isolation(auth_client, user_factory, institution_factory, db_session):
    inst_a = institution_factory(code="INST-TENANT-A", name="College A")
    inst_b = institution_factory(code="INST-TENANT-B", name="College B")

    user_a = user_factory(email="staff.a@college-a.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_a.id)
    user_b = user_factory(email="staff.b@college-b.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst_b.id)

    token_a = create_access_token(subject=str(user_a.id), role=user_a.role, institution_id=inst_a.id)
    token_b = create_access_token(subject=str(user_b.id), role=user_b.role, institution_id=inst_b.id)

    # User A creates an FDR for Institution A
    fdr_a = FDRInstrument(
        reference_number="REF-TENANT-A-01",
        institution_id=inst_a.id,
        bank_name="HDFC Bank",
        fdr_number="HDFC-A-101",
        principal_amount=Decimal("150000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2028, 1, 1),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr_a)
    db_session.flush()

    # User B attempts to access User A's FDR via GET -> 403 Forbidden
    res = auth_client.get(
        f"/api/v1/fdrs/{fdr_a.id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res.status_code == 403
    assert "Cross-institution data access is strictly prohibited" in res.json()["detail"]

    # User B attempts to list FDRs -> should only see Institution B records (0 records)
    res_list = auth_client.get(
        "/api/v1/fdrs",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res_list.status_code == 200
    assert res_list.json()["total"] == 0

    # User A lists FDRs -> sees their 1 record
    res_list_a = auth_client.get(
        "/api/v1/fdrs",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_list_a.status_code == 200
    assert res_list_a.json()["total"] == 1


def test_update_fdr_draft_only(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="UPD-INST-01")
    user = user_factory(email="staff@upd.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(user.id), role=user.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="REF-UPD-01",
        institution_id=inst.id,
        bank_name="Bank of India",
        fdr_number="BOI-12345",
        principal_amount=Decimal("400000.00"),
        issue_date=date(2026, 2, 1),
        maturity_date=date(2029, 2, 1),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # In DRAFT: Update is allowed
    res = auth_client.patch(
        f"/api/v1/fdrs/{fdr.id}",
        json={"branch_name": "Connaught Place", "interest_rate": "7.50"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["branch_name"] == "Connaught Place"

    # Move to ACTIVE
    fdr.status = FDRStatus.ACTIVE
    db_session.flush()

    # When ACTIVE: Direct edit is rejected with 400
    res_blocked = auth_client.patch(
        f"/api/v1/fdrs/{fdr.id}",
        json={"branch_name": "Attempted Unauthorized Edit"},
        headers=headers,
    )
    assert res_blocked.status_code == 400
    assert "Only DRAFT instruments permit field edits" in res_blocked.json()["detail"]


def test_fdr_lifecycle_transitions(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="LIFE-INST-01")
    staff = user_factory(email="staff@life.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    officer = user_factory(email="officer@life.edu", role=UserRole.VERIFICATION_OFFICER)

    staff_token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    officer_token = create_access_token(subject=str(officer.id), role=officer.role)

    fdr = FDRInstrument(
        reference_number="REF-LIFE-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-LIFE-100",
        principal_amount=Decimal("500000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.DRAFT,
    )
    db_session.add(fdr)
    db_session.flush()

    # 1. Submit: DRAFT -> SUBMITTED
    res_sub = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/submit",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert res_sub.status_code == 200
    assert res_sub.json()["status"] == "SUBMITTED"

    # 2. Activate: SUBMITTED -> ACTIVE (Officer only)
    res_act = auth_client.post(
        f"/api/v1/fdrs/{fdr.id}/activate",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_act.status_code == 200
    assert res_act.json()["status"] == "ACTIVE"
