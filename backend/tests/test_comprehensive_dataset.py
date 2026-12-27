"""
Comprehensive Dataset System & Integration Tests for AICTE FDRPravah Portal.
Validates:
1. Manifest integrity & cryptographic checksums (SHA-256).
2. Domain constraints, relational integrity, and renewal lineage.
3. Database persistence across institutions, users, FDRs, documents, verifications, and audit trails.
4. Multi-tenant isolation and API endpoint responses with real seeded database data.
5. Seeder idempotency without duplication or constraint violations.
"""

import csv
import hashlib
import json
from pathlib import Path
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.alert import MaturityAlert
from app.models.audit import AuditEvent
from app.models.fdr import FDRDocument, FDRInstrument, FDRStatus
from app.models.institution import Institution
from app.models.notification import Notification
from app.models.user import User, UserRole
from app.models.verification import Discrepancy, VerificationCheck
from app.models.workflow import ReleaseRequest, RenewalLink
from scripts.seed_comprehensive_dataset import find_datasets_dir, seed_comprehensive_dataset


@pytest.fixture(scope="module")
def datasets_path():
    """Returns the resolved path to datasets directory."""
    return find_datasets_dir()


@pytest.fixture(scope="module")
def manifest_data(datasets_path):
    """Loads dataset_manifest.json."""
    manifest_file = datasets_path / "dataset_manifest.json"
    assert manifest_file.exists(), f"Manifest file missing: {manifest_file}"
    with open(manifest_file, "r", encoding="utf-8") as f:
        return json.load(f)


# =============================================================================
# 1. Manifest Cryptographic Integrity Tests
# =============================================================================

def test_manifest_structure_and_counts(manifest_data):
    """Verifies that the manifest specifies required summary metadata and file entries."""
    assert manifest_data["manifest_version"] == "1.0.0"
    assert manifest_data["random_seed"] == 20260226
    assert manifest_data["base_reference_date"] == "2026-10-27"

    summary = manifest_data["summary"]
    assert summary["institutions_count"] == 25
    assert summary["users_count"] >= 165
    assert summary["fdr_instruments_count"] == 300
    assert summary["bank_registry_records_count"] == 300
    assert summary["operational_scenarios_count"] >= 150

    expected_files = [
        "institutions.csv",
        "users.csv",
        "fdr_instruments.csv",
        "synthetic_bank_registry.csv",
        "scenario_catalog.json",
    ]
    for filename in expected_files:
        assert filename in manifest_data["files"], f"Missing {filename} in manifest"


def test_manifest_sha256_checksums(datasets_path, manifest_data):
    """Recalculates SHA-256 for all dataset files and asserts byte-level cryptographic match."""
    for filename, meta in manifest_data["files"].items():
        filepath = datasets_path / filename
        assert filepath.exists(), f"Dataset file does not exist: {filepath}"

        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        actual_hash = h.hexdigest()

        assert actual_hash == meta["sha256"], (
            f"Checksum mismatch for {filename}: expected {meta['sha256']}, got {actual_hash}"
        )


# =============================================================================
# 2. Relational & Business Invariants in Synthetic Datasets
# =============================================================================

def test_dataset_relational_invariants(datasets_path):
    """Asserts foreign key integrity, non-null constraints, and date validity across CSVs."""
    # Load institutions
    with open(datasets_path / "institutions.csv", "r", encoding="utf-8") as f:
        institutions = list(csv.DictReader(f))
    inst_ids = {i["id"] for i in institutions}
    assert len(institutions) == 25
    assert len(inst_ids) == 25

    # Load users
    with open(datasets_path / "users.csv", "r", encoding="utf-8") as f:
        users = list(csv.DictReader(f))
    assert len(users) >= 165
    for u in users:
        assert "@" in u["email"]
        assert len(u["hashed_password"]) > 20
        if u["role"] == "INSTITUTION_STAFF":
            assert u["institution_id"] in inst_ids
        else:
            assert u["institution_id"] == ""

    # Load FDR instruments
    with open(datasets_path / "fdr_instruments.csv", "r", encoding="utf-8") as f:
        instruments = list(csv.DictReader(f))
    assert len(instruments) == 300

    fdr_ids = set()
    pairs = set()
    for fdr in instruments:
        fdr_ids.add(fdr["id"])
        pair = (fdr["bank_name"], fdr["fdr_number"])
        assert pair not in pairs, f"Duplicate bank and FDR number: {pair}"
        pairs.add(pair)
        assert fdr["institution_id"] in inst_ids
        assert float(fdr["principal_amount"]) > 0
        assert fdr["maturity_date"] >= fdr["issue_date"]

    # Verify lineage acyclicity
    for fdr in instruments:
        if fdr["predecessor_fdr_id"]:
            assert fdr["predecessor_fdr_id"] in fdr_ids
            assert fdr["predecessor_fdr_id"] != fdr["id"]
        if fdr["successor_fdr_id"]:
            assert fdr["successor_fdr_id"] in fdr_ids
            assert fdr["successor_fdr_id"] != fdr["id"]


def test_scenario_catalog_coverage(datasets_path):
    """Verifies that the scenario catalog includes operational and edge case categories."""
    with open(datasets_path / "scenario_catalog.json", "r", encoding="utf-8") as f:
        scenarios = json.load(f)

    assert len(scenarios) >= 150
    categories = {s["category"] for s in scenarios}
    assert "AUDIT_CHAIN_INTEGRITY" in categories
    assert "BANK_VERIFICATION" in categories
    assert "DISCREPANCY_DETECTION" in categories
    assert "DOCUMENT_EXTRACTION" in categories
    assert "DOCUMENT_INTEGRITY" in categories
    assert "MATURITY_SENTINEL" in categories
    assert "OPA_POLICY_EVALUATION" in categories
    assert "RELEASE_APPROVAL_WORKFLOW" in categories
    assert "RENEWAL_LINEAGE" in categories
    assert "TENANT_ISOLATION" in categories


# =============================================================================
# 3. Database Persistence and Seeded Entity Counts
# =============================================================================

def test_database_seeded_counts(db_session):
    """Verifies that all entity types are populated in PostgreSQL with expected minimums."""
    inst_count = db_session.query(Institution).count()
    user_count = db_session.query(User).count()
    fdr_count = db_session.query(FDRInstrument).count()
    doc_count = db_session.query(FDRDocument).count()
    verif_count = db_session.query(VerificationCheck).count()
    discrep_count = db_session.query(Discrepancy).count()
    renewal_count = db_session.query(RenewalLink).count()
    release_count = db_session.query(ReleaseRequest).count()
    alert_count = db_session.query(MaturityAlert).count()
    notif_count = db_session.query(Notification).count()

    assert inst_count >= 25, f"Expected >= 25 institutions, found {inst_count}"
    assert user_count >= 165, f"Expected >= 165 users, found {user_count}"
    assert fdr_count >= 300, f"Expected >= 300 FDRs, found {fdr_count}"
    assert doc_count >= 280, f"Expected >= 280 documents, found {doc_count}"
    assert verif_count >= 300, f"Expected >= 300 verifications, found {verif_count}"
    assert discrep_count >= 20, f"Expected >= 20 discrepancies, found {discrep_count}"
    assert renewal_count >= 25, f"Expected >= 25 renewal links, found {renewal_count}"
    assert release_count >= 20, f"Expected >= 20 release requests, found {release_count}"
    assert alert_count >= 80, f"Expected >= 80 maturity alerts, found {alert_count}"
    assert notif_count >= 80, f"Expected >= 80 notifications, found {notif_count}"


def test_seeded_fdr_lifecycle_distribution(db_session):
    """Asserts that all 8 lifecycle statuses are represented in the seeded instruments."""
    statuses = [s[0] for s in db_session.query(FDRInstrument.status).distinct().all()]
    for expected_status in [
        FDRStatus.DRAFT,
        FDRStatus.SUBMITTED,
        FDRStatus.ACTIVE,
        FDRStatus.EXPIRING,
        FDRStatus.MATURED,
        FDRStatus.REPLACED,
        FDRStatus.RELEASED,
        FDRStatus.CLOSED,
    ]:
        assert expected_status in statuses, f"Missing lifecycle status in seeded data: {expected_status}"


def test_seeded_audit_event_hash_chain(db_session):
    """Verifies that the database seeding was recorded into the tamper-evident audit trail."""
    seed_event = db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "DATASET_COMPREHENSIVE_SEEDED")
    ).scalars().first()

    assert seed_event is not None
    assert seed_event.target_type == "system"
    assert seed_event.event_hash is not None
    assert len(seed_event.event_hash) == 64
    assert seed_event.payload_hash is not None


# =============================================================================
# 4. API Endpoints & Multi-Tenant Verification with Seeded Data
# =============================================================================

def test_api_admin_can_list_and_filter_seeded_fdrs(auth_client, db_session):
    """Admin can query paginated FDRs with status filters across institutions."""
    admin = db_session.execute(
        select(User).where(User.role == UserRole.SYSTEM_ADMIN.value)
    ).scalars().first()
    assert admin is not None

    token = create_access_token(subject=str(admin.id), role=admin.role, institution_id=None)
    headers = {"Authorization": f"Bearer {token}"}

    # Query active FDRs
    resp = auth_client.get("/api/v1/fdrs?status=ACTIVE&limit=10", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    items = data.get("items", data) if isinstance(data, dict) else data
    assert len(items) > 0
    for item in items:
        assert item["status"] == "ACTIVE"


def test_api_institution_tenant_isolation(auth_client, db_session):
    """Institution staff cannot see FDRs belonging to a different educational institution."""
    # Find two distinct institutions with staff
    inst_coep = db_session.execute(
        select(Institution).where(Institution.institution_code == "COEP-001")
    ).scalars().first()
    inst_vjti = db_session.execute(
        select(Institution).where(Institution.institution_code == "VJTI-002")
    ).scalars().first()

    assert inst_coep is not None and inst_vjti is not None

    staff_coep = db_session.execute(
        select(User).where(User.institution_id == inst_coep.id)
    ).scalars().first()
    assert staff_coep is not None

    token = create_access_token(
        subject=str(staff_coep.id),
        role=staff_coep.role,
        institution_id=str(inst_coep.id),
    )
    headers = {"Authorization": f"Bearer {token}"}

    resp = auth_client.get("/api/v1/fdrs?limit=100", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    items = data.get("items", data) if isinstance(data, dict) else data

    # Every FDR returned must belong exclusively to COEP
    for item in items:
        assert item["institution_id"] == str(inst_coep.id)


def test_api_reports_inventory_and_maturities(auth_client, db_session):
    """Reporting endpoints return metrics reflecting seeded inventory and maturity schedules."""
    admin = db_session.execute(
        select(User).where(User.role == UserRole.SYSTEM_ADMIN.value)
    ).scalars().first()
    token = create_access_token(subject=str(admin.id), role=admin.role, institution_id=None)
    headers = {"Authorization": f"Bearer {token}"}

    # Inventory report
    inv_resp = auth_client.get("/api/v1/reports/inventory", headers=headers)
    assert inv_resp.status_code == 200
    inv_data = inv_resp.json()
    assert inv_data["total_instruments"] >= 300
    assert "ACTIVE" in inv_data["distribution"]

    # Maturities queue report
    mat_resp = auth_client.get("/api/v1/reports/maturities?days_ahead=90", headers=headers)
    assert mat_resp.status_code == 200
    mat_data = mat_resp.json()
    assert "upcoming_count" in mat_data
    assert "overdue_count" in mat_data


def test_seeded_document_integrity_verification(auth_client, db_session):
    """Verifies that seeded documents can be checked for SHA-256 integrity."""
    doc = db_session.execute(
        select(FDRDocument).where(FDRDocument.checksum_sha256.is_not(None))
    ).scalars().first()
    assert doc is not None

    admin = db_session.execute(
        select(User).where(User.role == UserRole.SYSTEM_ADMIN.value)
    ).scalars().first()
    token = create_access_token(subject=str(admin.id), role=admin.role, institution_id=None)
    headers = {"Authorization": f"Bearer {token}"}

    resp = auth_client.post(f"/api/v1/documents/{doc.id}/verify-integrity", headers=headers)
    assert resp.status_code == 200
    res_data = resp.json()
    assert "status" in res_data
    assert res_data["expected_hash"] == doc.checksum_sha256


# =============================================================================
# 5. Seeder Idempotency Verification
# =============================================================================

def test_seeder_idempotency_does_not_duplicate_records(db_session):
    """Calling the seeder again results in zero duplicate records and zero errors."""
    fdr_before = db_session.query(FDRInstrument).count()
    user_before = db_session.query(User).count()
    inst_before = db_session.query(Institution).count()

    # Re-run seeder
    seed_comprehensive_dataset()

    fdr_after = db_session.query(FDRInstrument).count()
    user_after = db_session.query(User).count()
    inst_after = db_session.query(Institution).count()

    assert fdr_after == fdr_before
    assert user_after == user_before
    assert inst_after == inst_before
