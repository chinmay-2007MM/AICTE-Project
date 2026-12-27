"""
Comprehensive Database Seeder for AICTE Security Deposit & FDR Management Portal (FDRPravah).
Idempotent script: Seeds validated synthetic datasets into PostgreSQL without duplicating or corrupting existing data.
Supports multi-tenant institutions, stakeholder users, FDR lifecycle states, renewal lineage, bank verifications,
discrepancies, documents with SHA-256 integrity, release requests, and maturity alerts.
"""

import csv
import datetime
import hashlib
from decimal import Decimal
from pathlib import Path
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

# Add /app or backend directory to sys.path if not present
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.alert import MaturityAlert
from app.models.audit import AuditEvent
from app.models.fdr import (
    DocumentReviewStatus,
    FDRDocument,
    FDRInstrument,
    FDRStatus,
    SourceVerificationStatus,
)
from app.models.institution import Institution
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import User, UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus, RenewalLink
from app.services.audit_service import record_audit_event


def find_datasets_dir() -> Path:
    """Locates the datasets directory across container and local environments."""
    candidates = [
        Path("/app/datasets"),
        BACKEND_DIR.parent / "datasets",
        BACKEND_DIR / "datasets",
        Path("./datasets"),
    ]
    for c in candidates:
        if c.exists() and (c / "institutions.csv").exists():
            return c
    raise FileNotFoundError("Could not locate datasets directory containing synthetic CSV files.")


def read_csv(filepath: Path):
    """Reads a CSV file into a list of dictionaries."""
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def seed_comprehensive_dataset():
    settings = get_settings()
    if settings.ENVIRONMENT.lower() == "production":
        print("ERROR: Comprehensive dataset seeding is strictly prohibited in production environments.")
        sys.exit(1)

    datasets_dir = find_datasets_dir()
    print("=" * 70)
    print("FDRPravah Comprehensive Dataset Seeder")
    print(f"Datasets Directory: {datasets_dir}")
    print("=" * 70)

    # Load dataset files
    institutions_rows = read_csv(datasets_dir / "institutions.csv")
    users_rows = read_csv(datasets_dir / "users.csv")
    fdr_rows = read_csv(datasets_dir / "fdr_instruments.csv")
    registry_rows = read_csv(datasets_dir / "synthetic_bank_registry.csv")

    db: Session = SessionLocal()
    try:
        # =====================================================================
        # 1. Institutions Seeding (Idempotent by institution_code)
        # =====================================================================
        print("\n[1/8] Seeding Educational Institutions...")
        inst_code_to_db_id = {}
        csv_inst_id_to_db_id = {}
        inst_created = 0
        inst_existing = 0

        for row in institutions_rows:
            code = row["institution_code"]
            existing = db.execute(
                select(Institution).where(Institution.institution_code == code)
            ).scalars().first()

            if not existing:
                inst_id = uuid.UUID(row["id"]) if row.get("id") else uuid.uuid4()
                inst = Institution(
                    id=inst_id,
                    institution_code=code,
                    institution_name=row["institution_name"],
                    address=row.get("address"),
                    state=row.get("state"),
                    contact_email=row.get("contact_email"),
                    contact_phone=row.get("contact_phone"),
                    is_active=row.get("is_active", "True").lower() in ("true", "1", "yes"),
                )
                db.add(inst)
                db.flush()
                inst_code_to_db_id[code] = inst.id
                csv_inst_id_to_db_id[row["id"]] = inst.id
                inst_created += 1
            else:
                inst_code_to_db_id[code] = existing.id
                csv_inst_id_to_db_id[row["id"]] = existing.id
                inst_existing += 1

        db.commit()
        print(f"  Institutions: {inst_created} created, {inst_existing} existing (Total: {len(institutions_rows)})")

        # =====================================================================
        # 2. Stakeholder Users Seeding (Idempotent by email)
        # =====================================================================
        print("\n[2/8] Seeding Stakeholder Users...")
        user_email_to_db_id = {}
        csv_user_id_to_db_id = {}
        users_created = 0
        users_existing = 0

        for row in users_rows:
            email = row["email"].lower()
            existing_user = db.execute(
                select(User).where(User.email == email)
            ).scalars().first()

            if not existing_user:
                u_id = uuid.UUID(row["id"]) if row.get("id") else uuid.uuid4()
                inst_id = None
                if row.get("institution_id") and row["institution_id"] in csv_inst_id_to_db_id:
                    inst_id = csv_inst_id_to_db_id[row["institution_id"]]

                user = User(
                    id=u_id,
                    institution_id=inst_id,
                    email=email,
                    hashed_password=row["hashed_password"],
                    full_name=row["full_name"],
                    role=row["role"],
                    is_active=row.get("is_active", "True").lower() in ("true", "1", "yes"),
                )
                db.add(user)
                db.flush()
                user_email_to_db_id[email] = user.id
                csv_user_id_to_db_id[row["id"]] = user.id
                users_created += 1
            else:
                user_email_to_db_id[email] = existing_user.id
                csv_user_id_to_db_id[row["id"]] = existing_user.id
                users_existing += 1

        db.commit()
        print(f"  Users: {users_created} created, {users_existing} existing (Total: {len(users_rows)})")

        # Pick default admin and verifier users for subsequent foreign keys
        admin_user_id = user_email_to_db_id.get("admin@aicte.gov.in")
        verifier_user_id = user_email_to_db_id.get("verifier@aicte.gov.in")

        # =====================================================================
        # 3. FDR Instruments Seeding (Pass 1: Insert, Pass 2: Lineage)
        # =====================================================================
        print("\n[3/8] Seeding Synthetic FDR Instruments...")
        csv_fdr_id_to_db_id = {}
        ref_to_fdr = {}
        fdr_created = 0
        fdr_existing = 0

        # Pass 1: Insert records without self-referential lineage
        for row in fdr_rows:
            ref = row["reference_number"]
            bank_name = row["bank_name"]
            fdr_num = row["fdr_number"]

            existing_fdr = db.execute(
                select(FDRInstrument).where(
                    (FDRInstrument.reference_number == ref)
                    | ((FDRInstrument.bank_name == bank_name) & (FDRInstrument.fdr_number == fdr_num))
                )
            ).scalars().first()

            if not existing_fdr:
                fdr_id = uuid.UUID(row["id"]) if row.get("id") else uuid.uuid4()
                inst_id = csv_inst_id_to_db_id[row["institution_id"]]

                fdr = FDRInstrument(
                    id=fdr_id,
                    reference_number=ref,
                    institution_id=inst_id,
                    bank_name=bank_name,
                    branch_name=row.get("branch_name"),
                    branch_code=row.get("branch_code"),
                    ifsc_code=row.get("ifsc_code"),
                    fdr_number=fdr_num,
                    principal_amount=Decimal(row["principal_amount"]),
                    currency=row.get("currency", "INR"),
                    issue_date=datetime.date.fromisoformat(row["issue_date"]),
                    maturity_date=datetime.date.fromisoformat(row["maturity_date"]),
                    interest_rate=Decimal(row["interest_rate"]) if row.get("interest_rate") else None,
                    beneficiary_name=row.get("beneficiary_name", "Member Secretary, AICTE"),
                    joint_holder_name=row.get("joint_holder_name"),
                    status=FDRStatus(row["status"]),
                    review_status=DocumentReviewStatus(row.get("review_status", "NOT_REVIEWED")),
                    source_verification_status=SourceVerificationStatus(
                        row.get("source_verification_status", "NOT_CHECKED")
                    ),
                    predecessor_fdr_id=None,
                    successor_fdr_id=None,
                )
                db.add(fdr)
                db.flush()
                csv_fdr_id_to_db_id[row["id"]] = fdr.id
                ref_to_fdr[ref] = fdr
                fdr_created += 1
            else:
                csv_fdr_id_to_db_id[row["id"]] = existing_fdr.id
                ref_to_fdr[ref] = existing_fdr
                fdr_existing += 1

        db.commit()

        # Pass 2: Update lineage links (predecessor / successor)
        links_updated = 0
        for row in fdr_rows:
            fdr_id = csv_fdr_id_to_db_id.get(row["id"])
            if not fdr_id:
                continue

            fdr = db.get(FDRInstrument, fdr_id)
            if not fdr:
                continue

            has_change = False
            if row.get("predecessor_fdr_id") and row["predecessor_fdr_id"] in csv_fdr_id_to_db_id:
                target_pred = csv_fdr_id_to_db_id[row["predecessor_fdr_id"]]
                if fdr.predecessor_fdr_id != target_pred:
                    fdr.predecessor_fdr_id = target_pred
                    has_change = True

            if row.get("successor_fdr_id") and row["successor_fdr_id"] in csv_fdr_id_to_db_id:
                target_succ = csv_fdr_id_to_db_id[row["successor_fdr_id"]]
                if fdr.successor_fdr_id != target_succ:
                    fdr.successor_fdr_id = target_succ
                    has_change = True

            if has_change:
                links_updated += 1

        db.commit()
        print(f"  FDRs: {fdr_created} created, {fdr_existing} existing (Lineage updated: {links_updated})")

        # =====================================================================
        # 4. Renewal Links Seeding (Idempotent by prior_fdr_id)
        # =====================================================================
        print("\n[4/8] Seeding Renewal Lineage Links...")
        renewal_created = 0
        for row in fdr_rows:
            if row.get("predecessor_fdr_id") and row["predecessor_fdr_id"] in csv_fdr_id_to_db_id:
                prior_id = csv_fdr_id_to_db_id[row["predecessor_fdr_id"]]
                succ_id = csv_fdr_id_to_db_id[row["id"]]

                existing_link = db.execute(
                    select(RenewalLink).where(RenewalLink.prior_fdr_id == prior_id)
                ).scalars().first()

                if not existing_link and prior_id != succ_id:
                    link = RenewalLink(
                        prior_fdr_id=prior_id,
                        successor_fdr_id=succ_id,
                        reason="Maturity reinvestment and interest rate revision",
                        created_by=admin_user_id or uuid.uuid4(),
                    )
                    db.add(link)
                    renewal_created += 1

        db.commit()
        print(f"  Renewal Links: {renewal_created} created.")

        # =====================================================================
        # 5. Documents & SHA-256 Baseline Seeding
        # =====================================================================
        print("\n[5/8] Seeding FDR Documents with SHA-256 Baselines...")
        docs_created = 0
        docs_existing = 0

        # Build institution to staff user lookup
        inst_staff_map = {}
        for row in users_rows:
            if row["role"] == UserRole.INSTITUTION_STAFF.value and row.get("institution_id"):
                db_inst_id = csv_inst_id_to_db_id.get(row["institution_id"])
                if db_inst_id and db_inst_id not in inst_staff_map:
                    inst_staff_map[db_inst_id] = csv_user_id_to_db_id.get(row["id"])

        for row in fdr_rows:
            fdr_id = csv_fdr_id_to_db_id[row["id"]]
            fdr_ref = row["reference_number"]

            # Only seed documents for non-draft or fully submitted instruments
            if row["status"] == "DRAFT":
                continue

            existing_doc = db.execute(
                select(FDRDocument).where(
                    (FDRDocument.fdr_id == fdr_id) & (FDRDocument.document_type == "FDR_RECEIPT")
                )
            ).scalars().first()

            if not existing_doc:
                inst_db_id = csv_inst_id_to_db_id[row["institution_id"]]
                uploaded_by = inst_staff_map.get(inst_db_id, admin_user_id)
                doc_hash = hashlib.sha256(f"DOC-SHA256-{fdr_ref}-{row['fdr_number']}".encode()).hexdigest()

                doc = FDRDocument(
                    fdr_id=fdr_id,
                    uploaded_by=uploaded_by,
                    document_name=f"{fdr_ref}_Receipt.pdf",
                    document_type="FDR_RECEIPT",
                    storage_path=f"documents/{fdr_id}/receipt.pdf",
                    mime_type="application/pdf",
                    file_size_bytes=245760,
                    checksum_sha256=doc_hash,
                    hash_algorithm="sha256",
                    integrity_status="VERIFIED",
                    last_verified_at=datetime.datetime.now(datetime.timezone.utc),
                    integrity_remarks="Cryptographic SHA-256 baseline established on initial registration.",
                    is_verified=True,
                    review_status=DocumentReviewStatus(row.get("review_status", "REVIEWED")),
                )
                db.add(doc)
                docs_created += 1
            else:
                docs_existing += 1

        db.commit()
        print(f"  Documents: {docs_created} created, {docs_existing} existing.")

        # =====================================================================
        # 6. Verification Checks & Discrepancies Seeding
        # =====================================================================
        print("\n[6/8] Seeding Bank Verification Checks & Field Discrepancies...")
        verif_created = 0
        discrep_created = 0

        # Build FDR quick lookup from database
        for reg in registry_rows:
            fdr_id = csv_fdr_id_to_db_id.get(reg["fdr_id"])
            if not fdr_id:
                continue

            existing_check = db.execute(
                select(VerificationCheck).where(
                    (VerificationCheck.fdr_id == fdr_id)
                    & (VerificationCheck.request_id == f"REQ-{reg['cbs_reference_id']}")
                )
            ).scalars().first()

            if not existing_check:
                check = VerificationCheck(
                    fdr_id=fdr_id,
                    provider="Prism-Bank-API-Mock",
                    mode="SIMULATED",
                    request_id=f"REQ-{reg['cbs_reference_id']}",
                    result=reg["outcome"],
                    response_summary={
                        "cbs_reference_id": reg["cbs_reference_id"],
                        "bank_name": reg["bank_name"],
                        "fdr_number": reg["fdr_number"],
                        "principal_amount": reg["cbs_recorded_principal"],
                        "maturity_date": reg["cbs_recorded_maturity_date"],
                        "lien_marked_to_aicte": reg["lien_marked_to_aicte"].lower() in ("true", "1"),
                        "is_confirmed": reg["is_confirmed"].lower() in ("true", "1"),
                        "scenario_label": reg.get("scenario_label"),
                        "error_code": reg.get("error_code") or None,
                    },
                    checked_by=verifier_user_id,
                )
                db.add(check)
                verif_created += 1

            # Discrepancies for mismatches
            outcome = reg["outcome"]
            prism_ex = reg.get("prism_example_header", "")
            if outcome == "MISMATCH" or "mismatch" in prism_ex:
                field_name = None
                if "amount_mismatch" in prism_ex:
                    field_name = "principal_amount"
                elif "fdr_no_mismatch" in prism_ex:
                    field_name = "fdr_number"
                elif "maturity_mismatch" in prism_ex:
                    field_name = "maturity_date"

                if field_name:
                    existing_disc = db.execute(
                        select(Discrepancy).where(
                            (Discrepancy.fdr_id == fdr_id) & (Discrepancy.field_name == field_name)
                        )
                    ).scalars().first()

                    if not existing_disc:
                        # Find corresponding FDR instrument
                        fdr_item = db.get(FDRInstrument, fdr_id)
                        if fdr_item:
                            submitted_val = {
                                "principal_amount": str(fdr_item.principal_amount),
                                "fdr_number": str(fdr_item.fdr_number),
                                "maturity_date": str(fdr_item.maturity_date),
                            }[field_name]

                            extracted_val = {
                                "principal_amount": reg["cbs_recorded_principal"],
                                "fdr_number": reg["fdr_number"],
                                "maturity_date": reg["cbs_recorded_maturity_date"],
                            }[field_name]

                            disc = Discrepancy(
                                fdr_id=fdr_id,
                                field_name=field_name,
                                submitted_value=submitted_val,
                                extracted_value=extracted_val,
                                severity="CRITICAL" if field_name != "maturity_date" else "WARNING",
                                status=DiscrepancyStatus.OPEN,
                            )
                            db.add(disc)
                            discrep_created += 1

        db.commit()
        print(f"  Verifications: {verif_created} checks recorded.")
        print(f"  Discrepancies: {discrep_created} discrepancies flagged.")

        # =====================================================================
        # 7. Release Requests, Alerts & Notifications Seeding
        # =====================================================================
        print("\n[7/8] Seeding Release Requests, Maturity Alerts & Notifications...")
        releases_created = 0
        alerts_created = 0
        notifs_created = 0

        for row in fdr_rows:
            fdr_id = csv_fdr_id_to_db_id[row["id"]]
            status = row["status"]
            inst_db_id = csv_inst_id_to_db_id[row["institution_id"]]
            staff_user = inst_staff_map.get(inst_db_id, admin_user_id)

            # Release Requests for RELEASED instruments
            if status == "RELEASED":
                existing_release = db.execute(
                    select(ReleaseRequest).where(ReleaseRequest.fdr_id == fdr_id)
                ).scalars().first()

                if not existing_release:
                    rel = ReleaseRequest(
                        fdr_id=fdr_id,
                        requested_by=staff_user,
                        reason="Approval received following 10-year lock-in period completion.",
                        status=ReleaseRequestStatus.COMPLETED,
                        reviewer_id=admin_user_id,
                        review_notes="All AICTE statutory conditions and tenure criteria satisfied.",
                        decision_reason="Eligible for full security deposit discharge.",
                        decision_at=datetime.datetime.now(datetime.timezone.utc),
                        discharge_evidence=f"SIMULATED-DISCHARGE-ADVICE-{row['reference_number']}",
                    )
                    db.add(rel)
                    releases_created += 1

            # Maturity Alerts & Notifications for EXPIRING and MATURED instruments
            if status in ("EXPIRING", "MATURED"):
                alert_type = "MATURITY_IN_30_DAYS" if status == "EXPIRING" else "MATURED"
                threshold = 30 if status == "EXPIRING" else 0
                due_date = datetime.date.fromisoformat(row["maturity_date"])

                existing_alert = db.execute(
                    select(MaturityAlert).where(
                        (MaturityAlert.fdr_id == fdr_id) & (MaturityAlert.alert_type == alert_type)
                    )
                ).scalars().first()

                if not existing_alert:
                    alert = MaturityAlert(
                        fdr_id=fdr_id,
                        alert_type=alert_type,
                        due_date=due_date,
                        threshold_days=threshold,
                        status="PENDING",
                        sent_at=datetime.datetime.now(datetime.timezone.utc),
                    )
                    db.add(alert)
                    alerts_created += 1

                # Idempotent Notification
                idempotency_key = f"NOTIF-ALERT-{fdr_id}-{alert_type}"
                existing_notif = db.execute(
                    select(Notification).where(Notification.idempotency_key == idempotency_key)
                ).scalars().first()

                if not existing_notif:
                    inst_obj = db.get(Institution, inst_db_id)
                    recipient = inst_obj.contact_email if inst_obj else "institution@aicte-india.org"
                    notif = Notification(
                        fdr_id=fdr_id,
                        institution_id=inst_db_id,
                        event_type=alert_type,
                        channel=NotificationChannel.EMAIL.value,
                        recipient=recipient,
                        subject=f"AICTE Security Deposit Alert: FDR {row['reference_number']} ({alert_type})",
                        body=(
                            f"Notice: FDR instrument {row['reference_number']} issued by {row['bank_name']} "
                            f"with maturity date {due_date} has reached threshold status {alert_type}."
                        ),
                        status=NotificationStatus.DELIVERED.value,
                        idempotency_key=idempotency_key,
                        sent_at=datetime.datetime.now(datetime.timezone.utc),
                    )
                    db.add(notif)
                    notifs_created += 1

        db.commit()
        print(f"  Release Requests: {releases_created} created.")
        print(f"  Maturity Alerts: {alerts_created} created.")
        print(f"  Notifications: {notifs_created} queued/delivered.")

        # =====================================================================
        # 8. Cryptographic Genesis Audit Event
        # =====================================================================
        print("\n[8/8] Recording Comprehensive Seeding Audit Event...")
        record_audit_event(
            db=db,
            action="DATASET_COMPREHENSIVE_SEEDED",
            target_type="system",
            target_id="fdr_database_bootstrap",
            actor=None,
            event_metadata={
                "institutions_count": len(institutions_rows),
                "users_count": len(users_rows),
                "fdr_instruments_count": len(fdr_rows),
                "bank_registry_records": len(registry_rows),
                "seed_version": "2026.02.26",
            },
        )
        db.commit()
        print("  Audit Trail: Tamper-evident hash chain event appended.")

        print("\n" + "=" * 70)
        print("Comprehensive database seeding finished successfully!")
        print("=" * 70)

    except Exception as exc:
        db.rollback()
        print(f"\nERROR during database seeding: {exc}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed_comprehensive_dataset()
