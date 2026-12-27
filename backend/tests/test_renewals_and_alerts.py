from datetime import date, timedelta
from decimal import Decimal
import pytest
from app.core.security import create_access_token
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.user import UserRole


def test_renewal_workflow_and_cycle_prevention(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="REN-INST-01")
    staff = user_factory(email="staff@ren.edu", role=UserRole.INSTITUTION_STAFF, institution_id=inst.id)
    token = create_access_token(subject=str(staff.id), role=staff.role, institution_id=inst.id)
    headers = {"Authorization": f"Bearer {token}"}

    today = date(2026, 1, 1)

    # 1. Original FDR (matured or active)
    fdr_old = FDRInstrument(
        reference_number="REF-OLD-01",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-OLD-001",
        principal_amount=Decimal("500000.00"),
        issue_date=today - timedelta(days=365 * 5),
        maturity_date=today,
        status=FDRStatus.MATURED,
    )
    db_session.add(fdr_old)
    db_session.flush()

    # 2. Successor FDR
    fdr_new = FDRInstrument(
        reference_number="REF-NEW-02",
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="SBI-NEW-002",
        principal_amount=Decimal("550000.00"),
        issue_date=today,
        maturity_date=today + timedelta(days=365 * 5),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr_new)
    db_session.flush()

    # Link renewal
    res = auth_client.post(
        f"/api/v1/fdrs/{fdr_old.id}/renew",
        json={"successor_fdr_id": str(fdr_new.id), "reason": "Tenure extended for 5 years at 7.25% interest."},
        headers=headers,
    )
    assert res.status_code == 201

    db_session.refresh(fdr_old)
    db_session.refresh(fdr_new)
    assert fdr_old.status == FDRStatus.REPLACED
    assert fdr_old.successor_fdr_id == fdr_new.id
    assert fdr_new.predecessor_fdr_id == fdr_old.id

    # Test lineage endpoint
    res_lineage = auth_client.get(f"/api/v1/fdrs/{fdr_new.id}/lineage", headers=headers)
    assert res_lineage.status_code == 200
    lineage_data = res_lineage.json()
    assert len(lineage_data["predecessors"]) == 1
    assert lineage_data["predecessors"][0]["reference_number"] == "REF-OLD-01"

    # Test cycle prevention: attempt to replace fdr_new with fdr_old -> Must be rejected (400)
    res_cycle = auth_client.post(
        f"/api/v1/fdrs/{fdr_new.id}/renew",
        json={"successor_fdr_id": str(fdr_old.id), "reason": "Attempting invalid cycle"},
        headers=headers,
    )
    assert res_cycle.status_code == 400
    assert "Cyclic replacement lineage detected" in res_cycle.json()["detail"]


def test_maturity_alert_idempotency(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="ALERT-INST-01")
    admin = user_factory(email="admin@aicte.gov.in", role=UserRole.SYSTEM_ADMIN)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    today = date.today()

    # Create FDR maturing in 20 days (should trigger MATURITY_IN_30_DAYS alert)
    fdr_near = FDRInstrument(
        reference_number="REF-ALERT-NEAR-01",
        institution_id=inst.id,
        bank_name="Punjab National Bank",
        fdr_number="PNB-ALERT-20",
        principal_amount=Decimal("300000.00"),
        issue_date=today - timedelta(days=365 * 3),
        maturity_date=today + timedelta(days=20),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr_near)
    db_session.flush()

    # 1. Run check: should generate 1 alert
    res1 = auth_client.post("/api/v1/alerts/run-check", headers=headers)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["new_alerts_created_count"] >= 1
    assert "MATURITY_IN_30_DAYS" in data1["created_alert_types"]

    # 2. Run check immediately again: MUST be IDEMPOTENT (0 new alerts created)
    res2 = auth_client.post("/api/v1/alerts/run-check", headers=headers)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["new_alerts_created_count"] == 0


def test_reports_and_csv_formula_injection_sanitization(auth_client, user_factory, institution_factory, db_session):
    inst = institution_factory(code="REP-INST-01", name="=CMD('calc.exe')!A1")  # Potential formula injection
    admin = user_factory(email="auditor@aicte.gov.in", role=UserRole.AUDITOR)
    token = create_access_token(subject=str(admin.id), role=admin.role)
    headers = {"Authorization": f"Bearer {token}"}

    fdr = FDRInstrument(
        reference_number="@SUM(1+1)",  # Potential formula injection
        institution_id=inst.id,
        bank_name="State Bank of India",
        fdr_number="+99112233",  # Potential formula injection
        principal_amount=Decimal("200000.00"),
        issue_date=date(2026, 1, 1),
        maturity_date=date(2031, 1, 1),
        status=FDRStatus.ACTIVE,
    )
    db_session.add(fdr)
    db_session.flush()

    # 1. Inventory Report
    res_inv = auth_client.get("/api/v1/reports/inventory", headers=headers)
    assert res_inv.status_code == 200
    inv_data = res_inv.json()
    assert inv_data["total_instruments"] >= 1
    assert Decimal(inv_data["total_principal_inr"]) >= Decimal("200000.00")

    # 2. CSV Export
    res_csv = auth_client.get("/api/v1/reports/export/fdrs.csv", headers=headers)
    assert res_csv.status_code == 200
    assert res_csv.headers["content-type"] == "text/csv; charset=utf-8"
    csv_text = res_csv.text

    # Verify formula injection sanitization: characters =, @, + are prepended with '
    assert "'@SUM(1+1)" in csv_text
    assert "'+99112233" in csv_text
    assert "'=CMD('calc.exe')!A1" in csv_text
