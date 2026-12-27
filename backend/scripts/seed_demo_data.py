"""
Seed demo users, institutions, and roles for AICTE Security Deposit & FDR Management Portal.
Idempotent script: Safe to run multiple times.
"""
import sys
import uuid
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.institution import Institution
from app.models.user import User, UserRole


def seed():
    from app.core.config import get_settings
    settings = get_settings()
    if settings.ENVIRONMENT.lower() == "production":
        print("❌ ERROR: Demo data seeding is strictly prohibited in production environments.")
        sys.exit(1)

    db = SessionLocal()
    try:
        print("🌱 Seeding Demo Institutions...")
        institutions_data = [
            {
                "institution_code": "COEP-001",
                "institution_name": "COEP Technological University",
                "address": "Wellesley Rd, Shivajinagar, Pune",
                "state": "Maharashtra",
                "contact_email": "principal@coep.example.edu",
                "contact_phone": "+91-20-25507000",
                "is_active": True,
            },
            {
                "institution_code": "VJTI-002",
                "institution_name": "Veermata Jijabai Technological Institute",
                "address": "H R Mahajani Rd, Matunga, Mumbai",
                "state": "Maharashtra",
                "contact_email": "director@vjti.example.edu",
                "contact_phone": "+91-22-24198101",
                "is_active": True,
            },
        ]

        institutions_map = {}
        for inst_data in institutions_data:
            existing = db.execute(
                select(Institution).where(Institution.institution_code == inst_data["institution_code"])
            ).scalars().first()

            if not existing:
                inst = Institution(**inst_data)
                db.add(inst)
                db.flush()
                print(f"  + Created Institution: {inst.institution_code} - {inst.institution_name}")
                institutions_map[inst.institution_code] = inst
            else:
                print(f"  = Existing Institution: {existing.institution_code}")
                institutions_map[existing.institution_code] = existing

        print("\n🌱 Seeding Stakeholder Users...")
        users_data = [
            {
                "email": "admin@aicte.gov.in",
                "password": "Admin@123456",
                "full_name": "AICTE Central Administrator",
                "role": UserRole.SYSTEM_ADMIN.value,
                "institution_id": None,
            },
            {
                "email": "verifier@aicte.gov.in",
                "password": "Admin@123456",
                "full_name": "AICTE Verification Officer",
                "role": UserRole.VERIFICATION_OFFICER.value,
                "institution_id": None,
            },
            {
                "email": "approver@aicte.gov.in",
                "password": "Admin@123456",
                "full_name": "AICTE Approval Officer",
                "role": UserRole.APPROVAL_OFFICER.value,
                "institution_id": None,
            },
            {
                "email": "auditor@aicte.gov.in",
                "password": "Admin@123456",
                "full_name": "Chief Auditor General",
                "role": UserRole.AUDITOR.value,
                "institution_id": None,
            },
            {
                "email": "staff@coep.example.edu",
                "password": "Staff@123456",
                "full_name": "COEP Finance Officer",
                "role": UserRole.INSTITUTION_STAFF.value,
                "institution_id": institutions_map["COEP-001"].id,
            },
            {
                "email": "staff@vjti.example.edu",
                "password": "Staff@123456",
                "full_name": "VJTI Accounts Registrar",
                "role": UserRole.INSTITUTION_STAFF.value,
                "institution_id": institutions_map["VJTI-002"].id,
            },
        ]

        for u_data in users_data:
            existing_user = db.execute(
                select(User).where(User.email == u_data["email"])
            ).scalars().first()

            if not existing_user:
                user = User(
                    email=u_data["email"],
                    hashed_password=get_password_hash(u_data["password"]),
                    full_name=u_data["full_name"],
                    role=u_data["role"],
                    institution_id=u_data["institution_id"],
                    is_active=True,
                )
                db.add(user)
                print(f"  + Created User: {user.email} [{user.role}]")
            else:
                existing_user.hashed_password = get_password_hash(u_data["password"])
                existing_user.full_name = u_data["full_name"]
                existing_user.role = u_data["role"]
                existing_user.is_active = True
                print(f"  = Synchronized User: {existing_user.email} [{existing_user.role}]")

        db.commit()
        print("\n✅ Seed data populated successfully!")

    except Exception as e:
        db.rollback()
        print(f"❌ Error during seed: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed()
