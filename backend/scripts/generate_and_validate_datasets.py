"""
Comprehensive Dataset Generator and Validator for AICTE FDRPravah Portal.
Generates 100% reproducible, validated synthetic datasets:
1. datasets/institutions.csv (~25 institutions)
2. datasets/users.csv (~160 stakeholder users)
3. datasets/fdr_instruments.csv (~300 FDR instruments across lifecycle states)
4. datasets/synthetic_bank_registry.csv (~300 bank core banking registry verification records)
5. datasets/scenario_catalog.json (~150 deterministic operational & compliance test scenarios)
6. datasets/dataset_manifest.json (Cryptographic manifest with row counts and SHA-256 digests)

Deterministic random seed: 20260226.
"""

import csv
import datetime
import hashlib
import json
import os
from pathlib import Path
import random
import uuid

# Base paths
def _find_datasets_dir() -> Path:
    for candidate in [
        Path(__file__).resolve().parent.parent.parent / "datasets",
        Path("/app/datasets"),
        Path(__file__).resolve().parent.parent / "datasets",
    ]:
        if candidate.exists():
            return candidate
    p = Path(__file__).resolve().parent.parent.parent / "datasets"
    p.mkdir(parents=True, exist_ok=True)
    return p

DATASETS_DIR = _find_datasets_dir()

# Fixed seed for reproducibility
RANDOM_SEED = 20260226
random.seed(RANDOM_SEED)

# Constant reference date for synthetic calculations
BASE_DATE = datetime.date(2026, 10, 27)

# Precomputed Bcrypt hashes for development passwords
ADMIN_PASSWORD_HASH = "$2b$12$aOdDvTmDDLd/WxmKPSq0De3.Pg.HAXY5qE2gLfve7IpJRcuh.KxLq"  # Admin@123456
STAFF_PASSWORD_HASH = "$2b$12$luubFqwrWO6/Rx8sqJ.VOe7ObLsuOQWNF3rUCgNb6xSiME.UXQE/K"  # Staff@123456
DEV_PASSWORD_HASH = ADMIN_PASSWORD_HASH

# Scheduled Commercial Banks
BANKS = [
    {
        "name": "State Bank of India",
        "ifsc_prefix": "SBIN",
        "branches": ["New Delhi Main", "Nariman Point Mumbai", "Shivajinagar Pune", "MG Road Bengaluru", "Park Street Kolkata"],
    },
    {
        "name": "HDFC Bank Limited",
        "ifsc_prefix": "HDFC",
        "branches": ["Connaught Place", "Bandra Kurla Complex", "Kothrud Pune", "Koramangala Bengaluru", "Ballygunge Kolkata"],
    },
    {
        "name": "ICICI Bank Limited",
        "ifsc_prefix": "ICIC",
        "branches": ["Barakhamba Road", "Bandra West", "Aundh Pune", "Indiranagar Bengaluru", "Salt Lake Kolkata"],
    },
    {
        "name": "Punjab National Bank",
        "ifsc_prefix": "PUNB",
        "branches": ["Parliament Street", "Fort Mumbai", "Camp Pune", "Jayanagar Bengaluru", "Dalhousie Square"],
    },
    {
        "name": "Canara Bank",
        "ifsc_prefix": "CNRB",
        "branches": ["Janpath New Delhi", "Churchgate Mumbai", "Deccan Gymkhana", "Town Hall Bengaluru", "College Street Kolkata"],
    },
    {
        "name": "Bank of Baroda",
        "ifsc_prefix": "BARB",
        "branches": ["Rajendra Place", "Ballard Estate", "Swargate Pune", "Malleshwaram Bengaluru", "Chowringhee Kolkata"],
    },
    {
        "name": "Axis Bank Limited",
        "ifsc_prefix": "UTIB",
        "branches": ["Green Park New Delhi", "Worli Mumbai", "Senapati Bapat Rd", "Whitefield Bengaluru", "Sector V Salt Lake"],
    },
    {
        "name": "Union Bank of India",
        "ifsc_prefix": "UBIN",
        "branches": ["Chandni Chowk", "Nariman Point", "FC Road Pune", "Basavanagudi Bengaluru", "Burrabazar Kolkata"],
    },
]

# 25 Indian Educational Institutions
INSTITUTIONS_SEED = [
    {
        "code": "COEP-001",
        "name": "COEP Technological University",
        "address": "Wellesley Rd, Shivajinagar, Pune, 411005",
        "state": "Maharashtra",
        "email": "director@coep.example.edu",
        "phone": "+91-20-25507000",
        "domain": "coep.example.edu",
    },
    {
        "code": "VJTI-002",
        "name": "Veermata Jijabai Technological Institute",
        "address": "H R Mahajani Rd, Matunga, Mumbai, 400019",
        "state": "Maharashtra",
        "email": "director@vjti.example.edu",
        "phone": "+91-22-24198101",
        "domain": "vjti.example.edu",
    },
    {
        "code": "AICTE-INST-003",
        "name": "Delhi Technological University",
        "address": "Shahbad Daulatpur, Main Bawana Road, Delhi, 110042",
        "state": "Delhi",
        "email": "registrar@dtu.example.edu",
        "phone": "+91-11-27871018",
        "domain": "dtu.example.edu",
    },
    {
        "code": "AICTE-INST-004",
        "name": "College of Engineering Guindy",
        "address": "12, Sardar Patel Rd, Guindy, Chennai, 600025",
        "state": "Tamil Nadu",
        "email": "dean@ceg.example.edu",
        "phone": "+91-44-22358491",
        "domain": "ceg.example.edu",
    },
    {
        "code": "AICTE-INST-005",
        "name": "Jadavpur University Faculty of Engineering",
        "address": "188, Raja S.C. Mallick Rd, Jadavpur, Kolkata, 700032",
        "state": "West Bengal",
        "email": "registrar@jadavpur.example.edu",
        "phone": "+91-33-24146666",
        "domain": "jadavpur.example.edu",
    },
    {
        "code": "AICTE-INST-006",
        "name": "BMS College of Engineering",
        "address": "Bull Temple Rd, Basavanagudi, Bengaluru, 560019",
        "state": "Karnataka",
        "email": "principal@bmsce.example.edu",
        "phone": "+91-80-26622130",
        "domain": "bmsce.example.edu",
    },
    {
        "code": "AICTE-INST-007",
        "name": "RV College of Engineering",
        "address": "Mysore Rd, RV Vidyaniketan, Bengaluru, 560059",
        "state": "Karnataka",
        "email": "principal@rvce.example.edu",
        "phone": "+91-80-68188100",
        "domain": "rvce.example.edu",
    },
    {
        "code": "AICTE-INST-008",
        "name": "PSG College of Technology",
        "address": "Avinashi Rd, Peelamedu, Coimbatore, 641004",
        "state": "Tamil Nadu",
        "email": "principal@psgtech.example.edu",
        "phone": "+91-422-2572177",
        "domain": "psgtech.example.edu",
    },
    {
        "code": "AICTE-INST-009",
        "name": "Thapar Institute of Engineering and Technology",
        "address": "Bhadson Rd, Adarsh Nagar, Patiala, 147004",
        "state": "Punjab",
        "email": "registrar@thapar.example.edu",
        "phone": "+91-175-2393021",
        "domain": "thapar.example.edu",
    },
    {
        "code": "AICTE-INST-010",
        "name": "Birla Institute of Technology Mesra",
        "address": "Mesra, Ranchi, 835215",
        "state": "Jharkhand",
        "email": "registrar@bitmesra.example.edu",
        "phone": "+91-651-2275444",
        "domain": "bitmesra.example.edu",
    },
    {
        "code": "AICTE-INST-011",
        "name": "Harcourt Butler Technical University",
        "address": "Nawabganj, Kanpur, 208002",
        "state": "Uttar Pradesh",
        "email": "registrar@hbtu.example.edu",
        "phone": "+91-512-2534001",
        "domain": "hbtu.example.edu",
    },
    {
        "code": "AICTE-INST-012",
        "name": "Institute of Chemical Technology Mumbai",
        "address": "Nathalal Parekh Marg, Matunga, Mumbai, 400019",
        "state": "Maharashtra",
        "email": "vc@ictmumbai.example.edu",
        "phone": "+91-22-33611111",
        "domain": "ictmumbai.example.edu",
    },
    {
        "code": "AICTE-INST-013",
        "name": "Walchand College of Engineering",
        "address": "A/P Vishrambag, Sangli, 416415",
        "state": "Maharashtra",
        "email": "director@walchand.example.edu",
        "phone": "+91-233-2229555",
        "domain": "walchand.example.edu",
    },
    {
        "code": "AICTE-INST-014",
        "name": "Sardar Patel Institute of Technology",
        "address": "Munshi Nagar, Andheri West, Mumbai, 400058",
        "state": "Maharashtra",
        "email": "principal@spit.example.edu",
        "phone": "+91-22-26707440",
        "domain": "spit.example.edu",
    },
    {
        "code": "AICTE-INST-015",
        "name": "Motilal Nehru National Institute of Technology",
        "address": "Teliarganj, Prayagraj, 211004",
        "state": "Uttar Pradesh",
        "email": "director@mnnit.example.edu",
        "phone": "+91-532-2545404",
        "domain": "mnnit.example.edu",
    },
    {
        "code": "AICTE-INST-016",
        "name": "Chaitanya Bharathi Institute of Technology",
        "address": "Gandipet, Hyderabad, 500075",
        "state": "Telangana",
        "email": "principal@cbit.example.edu",
        "phone": "+91-40-24193276",
        "domain": "cbit.example.edu",
    },
    {
        "code": "AICTE-INST-017",
        "name": "Vasavi College of Engineering",
        "address": "Ibrahimbagh, Hyderabad, 500031",
        "state": "Telangana",
        "email": "principal@vce.example.edu",
        "phone": "+91-40-23146002",
        "domain": "vce.example.edu",
    },
    {
        "code": "AICTE-INST-018",
        "name": "LD College of Engineering",
        "address": "120, Circular Road, Navrangpura, Ahmedabad, 380015",
        "state": "Gujarat",
        "email": "principal@ldce.example.edu",
        "phone": "+91-79-26302887",
        "domain": "ldce.example.edu",
    },
    {
        "code": "AICTE-INST-019",
        "name": "Government College of Technology Coimbatore",
        "address": "Thadagam Rd, Coimbatore, 641013",
        "state": "Tamil Nadu",
        "email": "principal@gct.example.edu",
        "phone": "+91-422-2432221",
        "domain": "gct.example.edu",
    },
    {
        "code": "AICTE-INST-020",
        "name": "Netaji Subhas University of Technology",
        "address": "Sector 3, Dwarka, New Delhi, 110078",
        "state": "Delhi",
        "email": "registrar@nsut.example.edu",
        "phone": "+91-11-25000100",
        "domain": "nsut.example.edu",
    },
    {
        "code": "AICTE-INST-021",
        "name": "Indira Gandhi Delhi Technical University for Women",
        "address": "James Church, Kashmere Gate, Delhi, 110006",
        "state": "Delhi",
        "email": "registrar@igdtuw.example.edu",
        "phone": "+91-11-23900220",
        "domain": "igdtuw.example.edu",
    },
    {
        "code": "AICTE-INST-022",
        "name": "University College of Engineering Osmania",
        "address": "Osmania University, Amberpet, Hyderabad, 500007",
        "state": "Telangana",
        "email": "principal@uceou.example.edu",
        "phone": "+91-40-27098254",
        "domain": "uceou.example.edu",
    },
    {
        "code": "AICTE-INST-023",
        "name": "Andhra University College of Engineering",
        "address": "South Campus, Andhra University, Visakhapatnam, 530003",
        "state": "Andhra Pradesh",
        "email": "principal@auce.example.edu",
        "phone": "+91-891-2844111",
        "domain": "auce.example.edu",
    },
    {
        "code": "AICTE-INST-024",
        "name": "Government Engineering College Thrissur",
        "address": "Engineering College PO, Ramavarmapuram, Thrissur, 680009",
        "state": "Kerala",
        "email": "principal@gectcr.example.edu",
        "phone": "+91-487-2334144",
        "domain": "gectcr.example.edu",
    },
    {
        "code": "AICTE-INST-025",
        "name": "The National Institute of Engineering Mysuru",
        "address": "Manandavadi Rd, Vidyaranyapura, Mysuru, 570008",
        "state": "Karnataka",
        "email": "principal@nie.example.edu",
        "phone": "+91-821-2480475",
        "domain": "nie.example.edu",
    },
]


def generate_institutions():
    """Generates 25 verified institutions with synthetic deterministic UUIDs."""
    institutions = []
    for inst in INSTITUTIONS_SEED:
        inst_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"inst.{inst['code']}.aicte.gov.in"))
        institutions.append({
            "id": inst_id,
            "institution_code": inst["code"],
            "institution_name": inst["name"],
            "address": inst["address"],
            "state": inst["state"],
            "contact_email": inst["email"],
            "contact_phone": inst["phone"],
            "is_active": "true",
            "domain": inst["domain"],
        })
    return institutions


def generate_users(institutions):
    """
    Generates users:
    - 15 Central AICTE Officers (System Admins, Verification Officers, Approval Officers, Auditors)
    - ~6 Institutional Staff per institution x 25 institutions = 150 institutional users
    Total users: ~165 users.
    """
    users = []

    # 1. Central AICTE Officers (Preserve existing seed logins exactly)
    central_officers = [
        ("admin@aicte.gov.in", "AICTE Central Administrator", "SYSTEM_ADMIN"),
        ("admin.compliance@aicte-india.org", "AICTE Compliance Director", "SYSTEM_ADMIN"),
        ("admin.systems@aicte-india.org", "AICTE Systems Engineer", "SYSTEM_ADMIN"),
        ("verifier@aicte.gov.in", "AICTE Verification Officer", "VERIFICATION_OFFICER"),
        ("verifier.south@aicte-india.org", "Southern Region Verifier", "VERIFICATION_OFFICER"),
        ("verifier.west@aicte-india.org", "Western Region Verifier", "VERIFICATION_OFFICER"),
        ("verifier.north@aicte-india.org", "Northern Region Verifier", "VERIFICATION_OFFICER"),
        ("approver@aicte.gov.in", "AICTE Approval Officer", "APPROVAL_OFFICER"),
        ("approver.finance@aicte-india.org", "Finance Approval Officer", "APPROVAL_OFFICER"),
        ("approver.legal@aicte-india.org", "Legal Approval Officer", "APPROVAL_OFFICER"),
        ("director.approvals@aicte-india.org", "Director of Institutional Approvals", "APPROVAL_OFFICER"),
        ("auditor@aicte.gov.in", "Chief Auditor General", "AUDITOR"),
        ("auditor.central@aicte-india.org", "Central Compliance Auditor", "AUDITOR"),
        ("auditor.cag@aicte-india.org", "External CAG Liaison", "AUDITOR"),
        ("auditor.vigilance@aicte-india.org", "Vigilance Audit Officer", "AUDITOR"),
    ]

    for email, full_name, role in central_officers:
        uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"user.{email}"))
        users.append({
            "id": uid,
            "institution_id": "",
            "email": email,
            "hashed_password": ADMIN_PASSWORD_HASH,
            "full_name": full_name,
            "role": role,
            "is_active": "true",
        })

    # 2. Institutional Staff (6 users per institution)
    staff_roles = [
        ("registrar", "Registrar & Authorized Signatory"),
        ("finance", "Finance & Accounts Head"),
        ("accounts", "Accounts Superintendent"),
        ("principal", "Principal / Director"),
        ("trustee", "Trust Secretary / Nominee"),
        ("fdr_nodal", "Nodal Deposit Coordinator"),
    ]

    # Predefined special cases from initial seed
    special_emails = {
        "COEP-001": "staff@coep.example.edu",
        "VJTI-002": "staff@vjti.example.edu",
    }

    for inst in institutions:
        inst_code = inst["institution_code"]
        inst_id = inst["id"]
        inst_domain = inst["domain"]

        # Preserve legacy staff accounts if applicable
        if inst_code in special_emails:
            legacy_email = special_emails[inst_code]
            uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"user.{legacy_email}"))
            users.append({
                "id": uid,
                "institution_id": inst_id,
                "email": legacy_email,
                "hashed_password": STAFF_PASSWORD_HASH,
                "full_name": f"{inst['institution_name']} Senior Finance Officer",
                "role": "INSTITUTION_STAFF",
                "is_active": "true",
            })

        for prefix, role_title in staff_roles:
            email = f"{prefix}@{inst_domain}"
            # Avoid duplicate if legacy matched
            if inst_code in special_emails and email == special_emails[inst_code]:
                continue

            uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"user.{email}"))
            users.append({
                "id": uid,
                "institution_id": inst_id,
                "email": email,
                "hashed_password": STAFF_PASSWORD_HASH,
                "full_name": f"{inst['institution_name']} {role_title}",
                "role": "INSTITUTION_STAFF",
                "is_active": "true",
            })

    return users


def generate_fdr_instruments(institutions, users):
    """
    Generates exactly 300 FDR instruments across varied lifecycle states,
    multi-tier maturity intervals, renewals lineage chains, and deliberate discrepancy scenarios.
    """
    instruments = []
    inst_ids = [inst["id"] for inst in institutions]

    # Map institution users for uploaded_by links
    inst_users = {}
    for u in users:
        iid = u["institution_id"]
        if iid:
            inst_users.setdefault(iid, []).append(u["id"])

    # Distribution of 300 instruments across lifecycle statuses:
    # ACTIVE: 110
    # EXPIRING: 45 (90d: 15, 60d: 15, 30d: 10, 15d: 5)
    # MATURED: 35 (due today: 5, matured recently: 30)
    # SUBMITTED: 35
    # DRAFT: 20
    # REPLACED: 25 (with renewal chains)
    # RELEASED: 20
    # CLOSED: 10
    # Total = 110 + 45 + 35 + 35 + 20 + 25 + 20 + 10 = 300

    # Amounts palette in INR (standard security deposit increments)
    amounts = [
        50000.00, 100000.00, 200000.00, 250000.00, 350000.00, 500000.00,
        750000.00, 1000000.00, 1250000.00, 1500000.00, 2000000.00, 2500000.00,
        3500000.00, 5000000.00,
    ]

    used_bank_fdr_pairs = set()

    def get_unique_bank_fdr_pair(bank_dict, seq_num):
        bname = bank_dict["name"]
        prefix = bank_dict["ifsc_prefix"]
        while True:
            fdr_num = f"{prefix}-FDR-2026-{seq_num:05d}"
            pair = (bname, fdr_num)
            if pair not in used_bank_fdr_pairs:
                used_bank_fdr_pairs.add(pair)
                return bname, fdr_num

    # We will build 300 instruments with index 1..300
    for idx in range(1, 301):
        ref_num = f"FDR-2026-{idx:06d}"
        fdr_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"fdr.{ref_num}"))
        inst_id = inst_ids[(idx - 1) % len(inst_ids)]
        bank_choice = BANKS[(idx - 1) % len(BANKS)]
        branch_choice = bank_choice["branches"][(idx - 1) % len(bank_choice["branches"])]
        ifsc_choice = f"{bank_choice['ifsc_prefix']}000{((idx * 7) % 8999) + 1000}"

        bank_name, fdr_number = get_unique_bank_fdr_pair(bank_choice, idx)
        amount = amounts[(idx - 1) % len(amounts)]
        interest_rate = round(6.50 + ((idx % 15) * 0.15), 2)

        # Default lifecycle mapping based on idx partition
        if idx <= 110:
            # ACTIVE
            status = "ACTIVE"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=180 + (idx * 3))
            maturity_date = BASE_DATE + datetime.timedelta(days=365 + (idx * 15))
        elif idx <= 155:
            # EXPIRING (partitioned by upcoming threshold)
            status = "EXPIRING"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=365 * 3)
            sub_idx = idx - 110
            if sub_idx <= 15:
                # 90d window (61-90 days remaining)
                maturity_date = BASE_DATE + datetime.timedelta(days=65 + (sub_idx % 25))
            elif sub_idx <= 30:
                # 60d window (31-60 days remaining)
                maturity_date = BASE_DATE + datetime.timedelta(days=35 + (sub_idx % 25))
            elif sub_idx <= 40:
                # 30d window (16-30 days remaining)
                maturity_date = BASE_DATE + datetime.timedelta(days=16 + (sub_idx % 14))
            else:
                # 15d window (1-15 days remaining)
                maturity_date = BASE_DATE + datetime.timedelta(days=1 + (sub_idx % 14))
        elif idx <= 190:
            # MATURED / OVERDUE
            status = "MATURED"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=365 * 5)
            sub_idx = idx - 155
            if sub_idx <= 5:
                # Matures TODAY
                maturity_date = BASE_DATE
            else:
                # Overdue by 1..60 days
                maturity_date = BASE_DATE - datetime.timedelta(days=1 + ((sub_idx - 5) * 2))
        elif idx <= 225:
            # SUBMITTED
            status = "SUBMITTED"
            review_status = "IN_REVIEW" if idx % 2 == 0 else "NOT_REVIEWED"
            verification_status = "NOT_CHECKED"
            issue_date = BASE_DATE - datetime.timedelta(days=15 + (idx % 20))
            maturity_date = issue_date + datetime.timedelta(days=365 * 3)
        elif idx <= 245:
            # DRAFT
            status = "DRAFT"
            review_status = "NOT_REVIEWED"
            verification_status = "NOT_CHECKED"
            issue_date = BASE_DATE - datetime.timedelta(days=5)
            maturity_date = issue_date + datetime.timedelta(days=365 * 3)
        elif idx <= 270:
            # REPLACED (Predecessor of renewal chain)
            status = "REPLACED"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=365 * 4)
            maturity_date = BASE_DATE - datetime.timedelta(days=30)
        elif idx <= 290:
            # RELEASED
            status = "RELEASED"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=365 * 3)
            maturity_date = BASE_DATE - datetime.timedelta(days=10)
        else:
            # CLOSED
            status = "CLOSED"
            review_status = "REVIEWED"
            verification_status = "SOURCE_CONFIRMED"
            issue_date = BASE_DATE - datetime.timedelta(days=365 * 5)
            maturity_date = BASE_DATE - datetime.timedelta(days=100)

        # Beneficiary designator
        beneficiary = "Member Secretary, AICTE"
        joint_holder = f"{institutions[(idx - 1) % len(institutions)]['institution_name']} President / Secretary"

        # Specific seeded discrepancy flags for scrutiny
        discrepancy_type = "NONE"
        if idx in [12, 45, 78, 105, 142]:
            discrepancy_type = "AMOUNT_MISMATCH"
            verification_status = "SIMULATED_MISMATCH"
        elif idx in [24, 62, 88, 118, 165]:
            discrepancy_type = "FDR_NUMBER_MISMATCH"
            verification_status = "SIMULATED_MISMATCH"
        elif idx in [33, 72, 94, 134, 182]:
            discrepancy_type = "MATURITY_DATE_MISMATCH"
            verification_status = "SIMULATED_MISMATCH"
        elif idx in [50, 99, 150]:
            discrepancy_type = "IFSC_MISMATCH"
            verification_status = "SIMULATED_MISMATCH"
        elif idx in [80, 160]:
            discrepancy_type = "BENEFICIARY_MISMATCH"
            verification_status = "SIMULATED_MISMATCH"
        elif idx in [210, 220]:
            discrepancy_type = "MISSING_MANDATORY_FIELD"
            review_status = "NEEDS_CORRECTION"

        instruments.append({
            "id": fdr_id,
            "reference_number": ref_num,
            "institution_id": inst_id,
            "bank_name": bank_name,
            "branch_name": branch_choice,
            "branch_code": f"BR-{((idx * 13) % 900) + 100}",
            "ifsc_code": ifsc_choice,
            "fdr_number": fdr_number,
            "principal_amount": f"{amount:.2f}",
            "currency": "INR",
            "issue_date": issue_date.isoformat(),
            "maturity_date": maturity_date.isoformat(),
            "interest_rate": f"{interest_rate:.2f}",
            "beneficiary_name": beneficiary,
            "joint_holder_name": joint_holder,
            "status": status,
            "review_status": review_status,
            "source_verification_status": verification_status,
            "discrepancy_type": discrepancy_type,
            "predecessor_fdr_id": "",
            "successor_fdr_id": "",
        })

    # Link renewal pairs: instruments 246..270 (REPLACED) link to successor active/submitted instruments
    for i, replaced_idx in enumerate(range(246, 271)):
        successor_idx = (i * 3) + 1  # links to one of the active instruments
        replaced_fdr = instruments[replaced_idx - 1]
        successor_fdr = instruments[successor_idx - 1]

        replaced_fdr["successor_fdr_id"] = successor_fdr["id"]
        successor_fdr["predecessor_fdr_id"] = replaced_fdr["id"]

    return instruments


def generate_synthetic_bank_registry(instruments):
    """
    Builds synthetic bank CBS verification registry records for Stoplight Prism & Simulated Bank Gateway.
    Maps directly to OpenAPI contract examples and scenarios.
    """
    registry = []

    for idx, fdr in enumerate(instruments, 1):
        fdr_id = fdr["id"]
        ref_num = fdr["reference_number"]
        fdr_num = fdr["fdr_number"]
        bname = fdr["bank_name"]
        declared_amount = float(fdr["principal_amount"])
        declared_ifsc = fdr["ifsc_code"]
        declared_maturity = fdr["maturity_date"]
        disc_type = fdr["discrepancy_type"]

        # Default matching record
        outcome = "CONFIRMED"
        cbs_amount = declared_amount
        cbs_fdr_num = fdr_num
        cbs_ifsc = declared_ifsc
        cbs_maturity = declared_maturity
        cbs_beneficiary = "Member Secretary, AICTE"
        lien_marked = True
        error_code = ""
        http_status = 200
        prism_example = "matching_fdr"
        scenario_label = "MATCHING_FDR"

        # Map seeded discrepancies into CBS simulation variations
        if disc_type == "AMOUNT_MISMATCH":
            outcome = "MISMATCH"
            cbs_amount = declared_amount + 50000.00
            prism_example = "amount_mismatch"
            scenario_label = "CBS_AMOUNT_DISCREPANCY"
        elif disc_type == "FDR_NUMBER_MISMATCH":
            outcome = "MISMATCH"
            cbs_fdr_num = f"{fdr_num}-ERR"
            prism_example = "fdr_no_mismatch"
            scenario_label = "CBS_IDENTIFIER_DISCREPANCY"
        elif disc_type == "MATURITY_DATE_MISMATCH":
            outcome = "MISMATCH"
            dt = datetime.date.fromisoformat(declared_maturity) + datetime.timedelta(days=90)
            cbs_maturity = dt.isoformat()
            prism_example = "maturity_mismatch"
            scenario_label = "CBS_TENURE_DISCREPANCY"
        elif disc_type == "IFSC_MISMATCH":
            outcome = "MISMATCH"
            cbs_ifsc = f"{declared_ifsc[:-3]}999"
            prism_example = "fdr_no_mismatch"
            scenario_label = "CBS_BRANCH_DISCREPANCY"
        elif disc_type == "BENEFICIARY_MISMATCH":
            outcome = "MISMATCH"
            cbs_beneficiary = "Principal, College Trust Only"
            lien_marked = False
            prism_example = "amount_mismatch"
            scenario_label = "CBS_LIEN_BENEFICIARY_DISCREPANCY"
        elif fdr["status"] in ["CLOSED", "RELEASED"] and idx % 2 == 0:
            outcome = "EXPIRED"
            prism_example = "expired_fdr"
            scenario_label = "CBS_LIQUIDATED_EXPIRED"
        elif idx in [295, 296]:
            outcome = "NOT_FOUND"
            error_code = "INSTRUMENT_NOT_FOUND"
            http_status = 404
            prism_example = "fdr_not_found"
            scenario_label = "CBS_RECORD_NOT_FOUND"
        elif idx in [297]:
            outcome = "RATE_LIMITED"
            error_code = "RATE_LIMIT_EXCEEDED"
            http_status = 429
            prism_example = "rate_limited"
            scenario_label = "CBS_RATE_LIMIT"
        elif idx in [298]:
            outcome = "GATEWAY_TIMEOUT"
            error_code = "GATEWAY_TIMEOUT"
            http_status = 504
            prism_example = "gateway_timeout"
            scenario_label = "CBS_TIMEOUT"
        elif idx in [299]:
            outcome = "INTERNAL_ERROR"
            error_code = "CBS_INTERNAL_ERROR"
            http_status = 500
            prism_example = "internal_error"
            scenario_label = "CBS_INTERNAL_FAILURE"
        elif idx in [300]:
            outcome = "MALFORMED_RESPONSE"
            error_code = "MALFORMED_UPSTREAM_RESPONSE"
            http_status = 502
            prism_example = "malformed_response"
            scenario_label = "CBS_MALFORMED_PAYLOAD"

        cbs_ref = f"CBS-SIM-{uuid.uuid5(uuid.NAMESPACE_DNS, f'cbs.{ref_num}').hex[:10].upper()}"

        registry.append({
            "fdr_id": fdr_id,
            "reference_number": ref_num,
            "bank_name": bname,
            "fdr_number": cbs_fdr_num,
            "cbs_reference_id": cbs_ref,
            "cbs_recorded_principal": f"{cbs_amount:.2f}",
            "cbs_recorded_currency": "INR",
            "cbs_recorded_issue_date": fdr["issue_date"],
            "cbs_recorded_maturity_date": cbs_maturity,
            "cbs_recorded_beneficiary": cbs_beneficiary,
            "cbs_recorded_ifsc": cbs_ifsc,
            "cbs_recorded_account_number": f"987654{idx:06d}",
            "lien_marked_to_aicte": "true" if lien_marked else "false",
            "outcome": outcome,
            "prism_example_header": f"example={prism_example}",
            "expected_http_status": http_status,
            "error_code": error_code,
            "scenario_label": scenario_label,
            "is_confirmed": "true" if outcome == "CONFIRMED" else "false",
        })

    return registry


def generate_scenario_catalog(institutions, users, instruments, bank_registry):
    """
    Builds approximately 150 deterministic operational test scenarios covering:
    - OCR field extraction
    - Discrepancy detection & four-eyes review
    - Bank verification simulation via Prism
    - OPA policy decisions
    - Release eligibility & authorization
    - Renewal lineage chains
    - Maturity reminder compliance windows
    - Notification retry tracking
    - Multi-tenant institution isolation
    - SHA-256 document cryptographic integrity
    - SHA-256 audit-chain verification
    """
    scenarios = []

    # 1. OCR Extraction Scenarios (20 cases)
    ocr_engines = ["docling", "tesseract"]
    for i in range(1, 21):
        fdr = instruments[i - 1]
        scenarios.append({
            "scenario_id": f"SCN-OCR-{i:03d}",
            "category": "DOCUMENT_EXTRACTION",
            "name": f"OCR Field Extraction - Instrument {fdr['reference_number']}",
            "input_reference": fdr["reference_number"],
            "engine": ocr_engines[i % len(ocr_engines)],
            "expected_outcome": "EXTRACTION_SUCCESS" if i <= 17 else "AMBIGUOUS_FIELDS",
            "confidence_threshold": 0.85 if i <= 17 else 0.65,
            "target_fields": [
                "bank_name", "fdr_number", "principal_amount",
                "issue_date", "maturity_date", "beneficiary",
            ],
            "expected_http_status": 200,
            "verification_rule": "Candidate fields extracted with confidence scores and provenance offsets",
        })

    # 2. Declared vs Extracted Cross-Field Discrepancy Scenarios (20 cases)
    for i in range(1, 21):
        fdr = instruments[i + 20]
        has_disc = fdr["discrepancy_type"] != "NONE"
        scenarios.append({
            "scenario_id": f"SCN-DISC-{i:03d}",
            "category": "DISCREPANCY_DETECTION",
            "name": f"Discrepancy Evaluation for {fdr['reference_number']}",
            "input_reference": fdr["reference_number"],
            "seeded_discrepancy_type": fdr["discrepancy_type"],
            "expected_outcome": "DISCREPANCY_DETECTED" if has_disc else "DISCREPANCY_CLEAN",
            "severity": "HIGH" if has_disc else "NONE",
            "four_eyes_required": has_disc,
            "expected_http_status": 200,
            "expected_audit_event": "DISCREPANCY_FLAGGED" if has_disc else "VERIFICATION_CHECK_PASSED",
        })

    # 3. Bank Verification Simulation & Prism Scenarios (25 cases)
    prism_scenarios = [
        ("matching_fdr", 200, "CONFIRMED", "MATCH"),
        ("amount_mismatch", 200, "MISMATCH", "MISMATCH"),
        ("fdr_no_mismatch", 200, "MISMATCH", "MISMATCH"),
        ("maturity_mismatch", 200, "MISMATCH", "MISMATCH"),
        ("expired_fdr", 200, "EXPIRED", "EXPIRED"),
        ("fdr_not_found", 404, "ERROR", "NOT_FOUND"),
        ("rate_limited", 429, "ERROR", "RATE_LIMIT"),
        ("gateway_timeout", 504, "ERROR", "TIMEOUT"),
        ("internal_error", 500, "ERROR", "UPSTREAM_ERROR"),
        ("malformed_response", 502, "ERROR", "MALFORMED"),
    ]
    for i in range(1, 26):
        scenario_def = prism_scenarios[(i - 1) % len(prism_scenarios)]
        fdr = instruments[i + 45]
        scenarios.append({
            "scenario_id": f"SCN-BNK-{i:03d}",
            "category": "BANK_VERIFICATION",
            "name": f"Prism CBS Gateway Verification - {scenario_def[0]}",
            "input_reference": fdr["reference_number"],
            "prism_prefer_header": f"example={scenario_def[0]}",
            "expected_http_status": scenario_def[1],
            "expected_outcome": scenario_def[2],
            "reconciliation_result": scenario_def[3],
            "provider_type": "PRISM",
            "security_guardrail": "Synthetic responses strictly quarantined from genuine banking confirmation",
        })

    # 4. OPA Policy Decisions & Governance (20 cases)
    opa_policies = [
        ("POL-SEC-01", "AICTE Security Deposit Minimum Amount Policy", "ALLOW"),
        ("POL-TEN-02", "Minimum Mandatory Tenure 3-Year Policy", "ALLOW"),
        ("POL-SOD-03", "Four-Eyes Separation of Duties for Release", "DENY_SELF_APPROVAL"),
        ("POL-SCB-04", "Scheduled Commercial Bank Eligibility Check", "ALLOW"),
    ]
    for i in range(1, 21):
        pol = opa_policies[(i - 1) % len(opa_policies)]
        fdr = instruments[i + 75]
        scenarios.append({
            "scenario_id": f"SCN-OPA-{i:03d}",
            "category": "OPA_POLICY_EVALUATION",
            "name": f"Policy Enforcement - {pol[0]}",
            "policy_code": pol[0],
            "policy_name": pol[1],
            "input_reference": fdr["reference_number"],
            "expected_decision": pol[2],
            "fail_closed_enforced": True,
            "expected_http_status": 200,
            "verification_rule": "OPA engine returns decision and reason code prior to state transition",
        })

    # 5. Release Eligibility & Four-Eyes Workflow (15 cases)
    for i in range(1, 16):
        fdr = instruments[i + 100]
        eligible = (i % 3 != 0)
        scenarios.append({
            "scenario_id": f"SCN-REL-{i:03d}",
            "category": "RELEASE_APPROVAL_WORKFLOW",
            "name": f"Deposit Release Request Workflow {i}",
            "input_reference": fdr["reference_number"],
            "eligible": eligible,
            "expected_outcome": "RELEASE_APPROVED" if eligible else "RELEASE_REJECTED",
            "four_eyes_role": "APPROVAL_OFFICER",
            "expected_http_status": 200 if eligible else 400,
            "audit_action": "RELEASE_REQUEST_DECIDED",
        })

    # 6. Renewal Lineage & Chain Tracking (15 cases)
    for i in range(1, 16):
        old_fdr = instruments[245 + i]  # Replaced
        new_fdr = instruments[(i * 3)]
        scenarios.append({
            "scenario_id": f"SCN-REN-{i:03d}",
            "category": "RENEWAL_LINEAGE",
            "name": f"Succession Chain Traceability - {old_fdr['reference_number']}",
            "predecessor_reference": old_fdr["reference_number"],
            "successor_reference": new_fdr["reference_number"],
            "expected_outcome": "LINEAGE_VALIDATED",
            "expected_http_status": 200,
            "invariants_checked": [
                "old_instrument_status_is_REPLACED",
                "new_instrument_has_valid_predecessor_id",
                "principal_amount_continuity_preserved",
            ],
        })

    # 7. Maturity Reminders & Threshold Scanning (15 cases)
    windows = [90, 60, 30, 15, 0, -5]
    for i in range(1, 16):
        win = windows[(i - 1) % len(windows)]
        scenarios.append({
            "scenario_id": f"SCN-MAT-{i:03d}",
            "category": "MATURITY_SENTINEL",
            "name": f"Maturity Notification Window {win} Days",
            "threshold_days": win,
            "expected_alert_type": f"MATURITY_IN_{win}_DAYS" if win > 0 else ("MATURED" if win == 0 else "OVERDUE"),
            "expected_status_transition": "EXPIRING" if 0 < win <= 30 else ("MATURED" if win <= 0 else "ACTIVE"),
            "idempotency_enforced": True,
            "expected_outcome": "REMINDER_ENQUEUED_IDEMPOTENTLY",
        })

    # 8. Bounded Notification Retries (10 cases)
    for i in range(1, 11):
        scenarios.append({
            "scenario_id": f"SCN-NOTIF-{i:03d}",
            "category": "NOTIFICATION_RELIABILITY",
            "name": f"Notification Delivery & Retry Bounding {i}",
            "channel": "EMAIL" if i % 2 == 0 else "SMS",
            "max_attempts": 3,
            "backoff_base_seconds": 300,
            "expected_outcome": "BOUNDED_RETRY_ENFORCED",
            "idempotency_key_format": "det-notif-{fdr_id}-{event_type}-{recipient}",
        })

    # 9. Multi-Tenant Institution Isolation (10 cases)
    for i in range(1, 11):
        inst_a = institutions[(i - 1) % len(institutions)]
        inst_b = institutions[i % len(institutions)]
        scenarios.append({
            "scenario_id": f"SCN-TENANT-{i:03d}",
            "category": "TENANT_ISOLATION",
            "name": f"Institution Boundary Check - {inst_a['institution_code']} vs {inst_b['institution_code']}",
            "acting_institution_id": inst_a["id"],
            "target_institution_id": inst_b["id"],
            "expected_outcome": "ACCESS_DENIED_HTTP_403",
            "expected_http_status": 403,
            "rule": "Staff of Institution A cannot read, upload, verify, or download records of Institution B",
        })

    # 10. SHA-256 Document Cryptographic Integrity (10 cases)
    for i in range(1, 11):
        is_tampered = (i % 2 == 0)
        scenarios.append({
            "scenario_id": f"SCN-HASH-{i:03d}",
            "category": "DOCUMENT_INTEGRITY",
            "name": f"Cryptographic Verification Case {i} ({'TAMPERED' if is_tampered else 'VALID'})",
            "algorithm": "sha256",
            "is_tampered": is_tampered,
            "expected_status": "MISMATCH" if is_tampered else "VERIFIED",
            "expected_is_valid": not is_tampered,
            "baseline_preserved": True,
            "audit_event_on_mismatch": "DOCUMENT_INTEGRITY_MISMATCH",
        })

    # 11. Tamper-Evident SHA-256 Audit Chain Verification (10 cases)
    for i in range(1, 11):
        scenarios.append({
            "scenario_id": f"SCN-AUDIT-{i:03d}",
            "category": "AUDIT_CHAIN_INTEGRITY",
            "name": f"Audit Chain Cryptographic Continuity Verification {i}",
            "genesis_block_hash": "0" * 64,
            "hashing_algorithm": "sha256",
            "expected_outcome": "CHAIN_INTEGRITY_VERIFIED",
            "expected_is_valid": True,
            "detection_guarantee": "Any modified event payload breaks child hash linkage immediately",
        })

    return scenarios


def validate_datasets(institutions, users, instruments, bank_registry, scenarios):
    """
    Enforces strict relational, semantic, and domain integrity rules across all datasets.
    Fails fast with detailed diagnostics if any violation is detected.
    """
    print("🔍 Running comprehensive dataset validation...")

    # 1. Institutions validation
    inst_ids = set()
    inst_codes = set()
    for inst in institutions:
        assert inst["id"], "Institution ID missing"
        assert inst["id"] not in inst_ids, f"Duplicate institution ID: {inst['id']}"
        assert inst["institution_code"] not in inst_codes, f"Duplicate institution code: {inst['institution_code']}"
        assert "@" in inst["contact_email"], f"Invalid contact email in {inst['institution_code']}"
        inst_ids.add(inst["id"])
        inst_codes.add(inst["institution_code"])

    assert len(institutions) == 25, f"Expected 25 institutions, found {len(institutions)}"
    print(f"  ✓ Institutions: {len(institutions)} unique records validated.")

    # 2. Users validation
    user_ids = set()
    user_emails = set()
    for u in users:
        assert u["id"] not in user_ids, f"Duplicate user ID: {u['id']}"
        assert u["email"].lower() not in user_emails, f"Duplicate user email: {u['email']}"
        assert u["role"] in [
            "SYSTEM_ADMIN", "VERIFICATION_OFFICER", "APPROVAL_OFFICER",
            "AUDITOR", "INSTITUTION_STAFF",
        ], f"Invalid role {u['role']}"

        if u["role"] == "INSTITUTION_STAFF":
            assert u["institution_id"] in inst_ids, f"Staff user {u['email']} points to invalid institution_id"
        else:
            assert u["institution_id"] == "", f"Central officer {u['email']} must not have institution_id"

        user_ids.add(u["id"])
        user_emails.add(u["email"].lower())

    assert len(users) >= 150, f"Expected at least 150 users, found {len(users)}"
    print(f"  ✓ Stakeholder Users: {len(users)} unique records validated.")

    # 3. FDR Instruments validation
    fdr_ids = set()
    fdr_refs = set()
    bank_fdr_pairs = set()

    for fdr in instruments:
        fid = fdr["id"]
        ref = fdr["reference_number"]
        pair = (fdr["bank_name"], fdr["fdr_number"])

        assert fid not in fdr_ids, f"Duplicate FDR ID: {fid}"
        assert ref not in fdr_refs, f"Duplicate reference number: {ref}"
        assert pair not in bank_fdr_pairs, f"Duplicate bank/fdr_number pair: {pair}"
        assert fdr["institution_id"] in inst_ids, f"FDR {ref} points to non-existent institution"

        principal = float(fdr["principal_amount"])
        assert principal > 0, f"Principal amount must be positive in {ref}"

        issue = datetime.date.fromisoformat(fdr["issue_date"])
        maturity = datetime.date.fromisoformat(fdr["maturity_date"])
        assert maturity >= issue, f"Maturity date precedes issue date in {ref}"

        assert fdr["status"] in [
            "DRAFT", "SUBMITTED", "ACTIVE", "EXPIRING",
            "MATURED", "REPLACED", "RELEASED", "CLOSED",
        ], f"Invalid status in {ref}"

        fdr_ids.add(fid)
        fdr_refs.add(ref)
        bank_fdr_pairs.add(pair)

    # Check renewal lineage consistency
    for fdr in instruments:
        if fdr["predecessor_fdr_id"]:
            assert fdr["predecessor_fdr_id"] in fdr_ids, f"Predecessor ID {fdr['predecessor_fdr_id']} not found"
        if fdr["successor_fdr_id"]:
            assert fdr["successor_fdr_id"] in fdr_ids, f"Successor ID {fdr['successor_fdr_id']} not found"

    assert len(instruments) == 300, f"Expected 300 FDRs, found {len(instruments)}"
    print(f"  ✓ Synthetic FDR Instruments: {len(instruments)} unique records validated.")

    # 4. Bank Registry validation
    reg_fdr_ids = set()
    for reg in bank_registry:
        assert reg["fdr_id"] in fdr_ids, f"Bank registry references invalid fdr_id: {reg['fdr_id']}"
        assert reg["fdr_id"] not in reg_fdr_ids, f"Duplicate registry entry for fdr_id: {reg['fdr_id']}"
        reg_fdr_ids.add(reg["fdr_id"])

    assert len(bank_registry) == 300, f"Expected 300 bank registry records, found {len(bank_registry)}"
    print(f"  ✓ Synthetic Bank Registry: {len(bank_registry)} records validated.")

    # 5. Scenario Catalog validation
    scn_ids = set()
    for scn in scenarios:
        sid = scn["scenario_id"]
        assert sid not in scn_ids, f"Duplicate scenario ID: {sid}"
        scn_ids.add(sid)

    assert len(scenarios) >= 150, f"Expected at least 150 scenarios, found {len(scenarios)}"
    print(f"  ✓ Operational Scenario Catalog: {len(scenarios)} deterministic test cases validated.")

    print("🎉 All validation checks passed successfully!")


def compute_sha256(filepath):
    """Computes hexadecimal SHA-256 digest of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def write_csv(filepath, rows, fieldnames):
    """Writes a list of dicts to CSV."""
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    print("=" * 70)
    print("FDRPravah Synthetic Dataset Generator & Integrity Pipeline")
    print(f"Workspace Directory: {DATASETS_DIR}")
    print(f"Deterministic Random Seed: {RANDOM_SEED}")
    print("=" * 70)

    # 1. Generate data
    institutions = generate_institutions()
    users = generate_users(institutions)
    instruments = generate_fdr_instruments(institutions, users)
    bank_registry = generate_synthetic_bank_registry(instruments)
    scenarios = generate_scenario_catalog(institutions, users, instruments, bank_registry)

    # 2. Validate data
    validate_datasets(institutions, users, instruments, bank_registry, scenarios)

    # 3. Write CSV & JSON files
    institutions_file = DATASETS_DIR / "institutions.csv"
    users_file = DATASETS_DIR / "users.csv"
    fdr_file = DATASETS_DIR / "fdr_instruments.csv"
    registry_file = DATASETS_DIR / "synthetic_bank_registry.csv"
    scenarios_file = DATASETS_DIR / "scenario_catalog.json"
    manifest_file = DATASETS_DIR / "dataset_manifest.json"

    # Clean domain column from institutions before writing
    clean_inst = [{k: v for k, v in inst.items() if k != "domain"} for inst in institutions]
    write_csv(
        institutions_file,
        clean_inst,
        [
            "id", "institution_code", "institution_name", "address",
            "state", "contact_email", "contact_phone", "is_active",
        ],
    )
    print(f"💾 Written: {institutions_file.name} ({len(institutions)} rows)")

    write_csv(
        users_file,
        users,
        ["id", "institution_id", "email", "hashed_password", "full_name", "role", "is_active"],
    )
    print(f"💾 Written: {users_file.name} ({len(users)} rows)")

    write_csv(
        fdr_file,
        instruments,
        [
            "id", "reference_number", "institution_id", "bank_name", "branch_name",
            "branch_code", "ifsc_code", "fdr_number", "principal_amount", "currency",
            "issue_date", "maturity_date", "interest_rate", "beneficiary_name",
            "joint_holder_name", "status", "review_status", "source_verification_status",
            "discrepancy_type", "predecessor_fdr_id", "successor_fdr_id",
        ],
    )
    print(f"💾 Written: {fdr_file.name} ({len(instruments)} rows)")

    write_csv(
        registry_file,
        bank_registry,
        [
            "fdr_id", "reference_number", "bank_name", "fdr_number", "cbs_reference_id",
            "cbs_recorded_principal", "cbs_recorded_currency", "cbs_recorded_issue_date",
            "cbs_recorded_maturity_date", "cbs_recorded_beneficiary", "cbs_recorded_ifsc",
            "cbs_recorded_account_number", "lien_marked_to_aicte", "outcome",
            "prism_example_header", "expected_http_status", "error_code",
            "scenario_label", "is_confirmed",
        ],
    )
    print(f"💾 Written: {registry_file.name} ({len(bank_registry)} rows)")

    with open(scenarios_file, "w", encoding="utf-8") as f:
        json.dump(scenarios, f, indent=2)
    print(f"💾 Written: {scenarios_file.name} ({len(scenarios)} scenarios)")

    # 4. Generate manifest with row counts, checksums, and schema metadata
    manifest = {
        "manifest_version": "1.0.0",
        "dataset_name": "FDRPravah Synthetic Engineering & Verification Suite",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "base_reference_date": BASE_DATE.isoformat(),
        "summary": {
            "institutions_count": len(institutions),
            "users_count": len(users),
            "fdr_instruments_count": len(instruments),
            "bank_registry_records_count": len(bank_registry),
            "operational_scenarios_count": len(scenarios),
        },
        "files": {
            "institutions.csv": {
                "rows": len(institutions),
                "sha256": compute_sha256(institutions_file),
                "description": "25 accredited institutions with contact details and states",
            },
            "users.csv": {
                "rows": len(users),
                "sha256": compute_sha256(users_file),
                "description": "Stakeholder accounts across 5 standard AICTE roles with hashed credentials",
            },
            "fdr_instruments.csv": {
                "rows": len(instruments),
                "sha256": compute_sha256(fdr_file),
                "description": "300 FDRs across all lifecycle statuses, renewals lineage, and discrepancy states",
            },
            "synthetic_bank_registry.csv": {
                "rows": len(bank_registry),
                "sha256": compute_sha256(registry_file),
                "description": "300 bank Core Banking System simulated records aligned with Stoplight Prism",
            },
            "scenario_catalog.json": {
                "scenarios": len(scenarios),
                "sha256": compute_sha256(scenarios_file),
                "description": "150 deterministic operational, security, and compliance test scenarios",
            },
        },
    }

    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"💾 Written: {manifest_file.name}")
    print("=" * 70)
    print("✨ Dataset generation and validation completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
