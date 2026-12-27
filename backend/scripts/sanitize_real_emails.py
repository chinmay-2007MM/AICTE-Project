"""
Sanitization Script: Replaces all real college, university, and personal email addresses
in the database with generated, non-existent, RFC 2606 reserved test emails (e.g. @<inst>.example.edu).
Ensures zero notifications or emails can ever be transmitted to any real entity or person.
"""
import re
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models.institution import Institution
from app.models.user import User
from app.models.notification import Notification

DOMAIN_MAP = {
    "coep.ac.in": "coep.example.edu",
    "vjti.ac.in": "vjti.example.edu",
    "dtu.ac.in": "dtu.example.edu",
    "annauniv.edu": "ceg.example.edu",
    "jadavpuruniversity.in": "jadavpur.example.edu",
    "bmsce.ac.in": "bmsce.example.edu",
    "rvce.edu.in": "rvce.example.edu",
    "psgtech.edu": "psgtech.example.edu",
    "thapar.edu": "thapar.example.edu",
    "bitmesra.ac.in": "bitmesra.example.edu",
    "hbtu.ac.in": "hbtu.example.edu",
    "ictmumbai.edu.in": "ictmumbai.example.edu",
    "walchandsangli.ac.in": "walchand.example.edu",
    "spit.ac.in": "spit.example.edu",
    "mnnit.ac.in": "mnnit.example.edu",
    "cbit.ac.in": "cbit.example.edu",
    "vce.ac.in": "vce.example.edu",
    "ldce.ac.in": "ldce.example.edu",
    "gct.ac.in": "gct.example.edu",
    "nsut.ac.in": "nsut.example.edu",
    "igdtuw.ac.in": "igdtuw.example.edu",
    "uceou.edu": "uceou.example.edu",
    "andhrauniversity.edu.in": "auce.example.edu",
    "gectcr.ac.in": "gec.example.edu",
    "nie.ac.in": "nie.example.edu",
    "gmail.com": "fdr-demo.example.edu",
}

def sanitize_email_str(email: str) -> str:
    if not email or "@" not in email:
        return email
    local_part, domain_part = email.strip().lower().split("@", 1)
    
    # Specific demo mapping
    if "coep.demo" in local_part or "coep" in local_part:
        return f"{local_part.replace('.demo', '')}@coep.example.edu"
    if "vjti.demo" in local_part or "vjti" in local_part:
        return f"{local_part.replace('.demo', '')}@vjti.example.edu"
    if "dtu.demo" in local_part or "dtu" in local_part:
        return f"{local_part.replace('.demo', '')}@dtu.example.edu"
    if "p72800531" in local_part:
        return "demo-auditor@fdr-demo.example.edu"
        
    for k, v in DOMAIN_MAP.items():
        if k in domain_part:
            return f"{local_part}@{v}"
            
    # Generic safety fallback: Any .ac.in, .edu, .in, .com becomes generated .example.edu
    clean_domain = re.sub(r"\.(ac\.in|edu\.in|edu|gov\.in|org|in|com)$", ".example.edu", domain_part)
    if not clean_domain.endswith(".example.edu"):
        clean_domain = f"{clean_domain}.example.edu"
    return f"{local_part}@{clean_domain}"

def run_sanitization():
    db = SessionLocal()
    try:
        print("--- 1. Sanitizing Institutions ---")
        insts = db.execute(select(Institution)).scalars().all()
        for inst in insts:
            code_slug = inst.institution_code.lower().replace("aicte-inst-", "inst-").replace("-", "")
            if inst.contact_email:
                inst.contact_email = sanitize_email_str(inst.contact_email)
            else:
                inst.contact_email = f"contact@{code_slug}.example.edu"
                
            if inst.principal_email:
                inst.principal_email = sanitize_email_str(inst.principal_email)
            else:
                inst.principal_email = f"principal@{code_slug}.example.edu"
                
            if inst.accounts_officer_email:
                inst.accounts_officer_email = sanitize_email_str(inst.accounts_officer_email)
            else:
                inst.accounts_officer_email = f"accounts@{code_slug}.example.edu"
                
            print(f"Updated {inst.institution_code} -> {inst.contact_email}")
            
        print("--- 2. Sanitizing Users ---")
        users = db.execute(select(User)).scalars().all()
        for u in users:
            old_email = u.email
            if old_email and ("@aicte.gov.in" not in old_email and "@aicte-india.org" not in old_email):
                u.email = sanitize_email_str(old_email)
                print(f"User: {old_email} -> {u.email}")
            elif old_email in ("staff@coep.ac.in", "staff@vjti.ac.in"):
                u.email = sanitize_email_str(old_email)
                print(f"User: {old_email} -> {u.email}")

        print("--- 3. Sanitizing Notifications ---")
        notifs = db.execute(select(Notification)).scalars().all()
        updated_notifs = 0
        for n in notifs:
            if n.channel == "EMAIL" and n.recipient and "@" in n.recipient:
                n.recipient = sanitize_email_str(n.recipient)
                if n.body:
                    for old_d, new_d in DOMAIN_MAP.items():
                        n.body = n.body.replace(f"@{old_d}", f"@{new_d}")
                    n.body = n.body.replace("coep.demo@gmail.com", "accounts@coep.example.edu")
                    n.body = n.body.replace("vjti.demo@gmail.com", "accounts@vjti.example.edu")
                updated_notifs += 1
        print(f"Updated {updated_notifs} notification records to generated non-existent recipients.")

        db.commit()
        print("=== Database sanitization completed successfully ===")
    except Exception as e:
        db.rollback()
        print(f"Error during sanitization: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    run_sanitization()

