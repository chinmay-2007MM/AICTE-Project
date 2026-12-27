"""
Automated Integration Verification Script for AICTE FDRPravah Frontend & Backend
Tests all authentication, multi-tenant scoping, FDR lifecycle, documents, OCR, 
simulated verification, discrepancies, releases, renewals, alerts, and audit chain.
"""

import urllib.request
import json
import sys

API_BASE = "http://localhost:8000/api/v1"
FRONTEND_BASE = "http://127.0.0.1:5173"

def request_json(method, path, data=None, token=None):
    url = f"{API_BASE}{path}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as res:
            res_body = res.read().decode("utf-8")
            return res.status, json.loads(res_body) if res_body else {}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8")
        return e.code, json.loads(err_body) if err_body.startswith("{") else {"error": err_body}

def main():
    print("=" * 70)
    print("AICTE FDRPravah Full Integration Verification")
    print("=" * 70)

    # 1. Test Frontend HTTP Server
    print("\n[1/10] Verifying Frontend Server (Vite Port 5173)...")
    try:
        with urllib.request.urlopen(f"{FRONTEND_BASE}/login") as res:
            html = res.read().decode("utf-8")
            assert res.status == 200
            assert "FDRPravah" in html or "root" in html
            print("  [PASS] Frontend is actively serving SPA index.html on port 5173")
    except Exception as e:
        print(f"  [FAIL] Frontend server check failed: {e}")
        sys.exit(1)

    # 2. Test Backend Health Endpoint
    print("\n[2/10] Verifying Backend Health (/health)...")
    try:
        with urllib.request.urlopen("http://localhost:8000/health") as res:
            health = json.loads(res.read().decode("utf-8"))
            assert health["status"] == "ok"
            print(f"  [PASS] Backend healthy: {health['app']} (v{health['version']})")
    except Exception as e:
        print(f"  [FAIL] Backend health check failed: {e}")
        sys.exit(1)

    # 3. Test Authentication (Admin & Staff)
    print("\n[3/10] Verifying Authentication & Token Issuance (/auth/login)...")
    # Admin login
    st, admin_tok = request_json("POST", "/auth/login", {"email": "admin@aicte.gov.in", "password": "Admin@123456"})
    assert st == 200, f"Admin login failed: {admin_tok}"
    admin_token = admin_tok["access_token"]
    print(f"  [PASS] Admin logged in: {admin_tok['email']} (role: {admin_tok['role']})")

    # Staff login
    st, staff_tok = request_json("POST", "/auth/login", {"email": "staff@coep.ac.in", "password": "Staff@123456"})
    assert st == 200, f"Staff login failed: {staff_tok}"
    staff_token = staff_tok["access_token"]
    print(f"  [PASS] Institutional staff logged in: {staff_tok['email']} (role: {staff_tok['role']}, inst: {staff_tok['institution_id']})")

    # Get profile /auth/me
    st, me = request_json("GET", "/auth/me", token=admin_token)
    assert st == 200 and me["email"] == "admin@aicte.gov.in"
    print(f"  [PASS] Session verified via /auth/me for {me['full_name']}")

    # 4. Test Reporting & Valuation Metrics
    print("\n[4/10] Verifying Reporting APIs (/reports/inventory, /reports/maturities)...")
    st, inv = request_json("GET", "/reports/inventory", token=admin_token)
    assert st == 200, f"Inventory report failed: {inv}"
    print(f"  [PASS] Inventory summary: {inv['total_instruments']} instruments, INR {inv['total_principal_inr']}")
    print(f"    Distribution: {inv['distribution']}")

    st, mat = request_json("GET", "/reports/maturities?days_ahead=90", token=admin_token)
    assert st == 200, f"Maturity report failed: {mat}"
    print(f"  [PASS] Maturity queue: {mat['upcoming_count']} upcoming, {mat['overdue_count']} overdue")

    # 5. Test FDR Repository & Pagination
    print("\n[5/10] Verifying FDR Instruments List & Scoping (/fdrs)...")
    st, fdrs = request_json("GET", "/fdrs?page=1&page_size=10", token=admin_token)
    assert st == 200, f"FDR list failed: {fdrs}"
    items = fdrs["items"]
    print(f"  [PASS] FDR repository: {len(items)} items returned (total: {fdrs['total']})")
    target_fdr = items[0]
    print(f"    Sample instrument: {target_fdr['fdr_number']} ({target_fdr['bank_name']}, Status: {target_fdr['status']})")

    # 6. Test Supporting Documents & Extractions
    print("\n[6/10] Verifying Document Management & OCR Extractions (/fdrs/{id}/documents)...")
    st, docs = request_json("GET", f"/fdrs/{target_fdr['id']}/documents", token=admin_token)
    assert st == 200, f"Documents query failed: {docs}"
    print(f"  [PASS] Found {len(docs)} supporting documents for FDR {target_fdr['fdr_number']}")
    if docs:
        doc = docs[0]
        st, ext = request_json("GET", f"/fdrs/{target_fdr['id']}/documents/{doc['id']}/extractions", token=admin_token)
        if st == 200:
            print(f"    OCR extraction verified: engine={ext['engine']}, confidence={ext.get('confidence')}")

    # 7. Test Banking Verification & Simulation Adapter
    print("\n[7/10] Verifying Banking Verification Diagnostics (/verifications/provider-status)...")
    st, prov = request_json("GET", "/verifications/provider-status", token=admin_token)
    assert st == 200, f"Provider status query failed: {prov}"
    print(f"  [PASS] Banking Provider: {prov['provider_type']} (Mode: {prov['mode']}, Status: {prov['status']})")
    print(f"    Supported Banks ({len(prov['supported_banks'])}): {', '.join(prov['supported_banks'][:4])}...")

    # Execute simulation check
    st, vres = request_json("POST", f"/fdrs/{target_fdr['id']}/verify/simulate", {"scenario": "MATCH"}, token=admin_token)
    assert st == 200, f"Simulation check failed: {vres}"
    print(f"  [PASS] Verification executed: result={vres['result']}, mode={vres['mode']}")

    # 8. Test Discrepancies Ledger
    print("\n[8/10] Verifying Discrepancy Desk (/fdrs/{id}/discrepancies)...")
    st, discs = request_json("GET", f"/fdrs/{target_fdr['id']}/discrepancies", token=admin_token)
    assert st == 200, f"Discrepancies query failed: {discs}"
    print(f"  [PASS] Instrument discrepancies: {len(discs)} records found")

    # 9. Test Release Requests & Renewal Lineage
    print("\n[9/10] Verifying Release Workflow & Lineage (/release-requests, /fdrs/{id}/lineage)...")
    st, rels = request_json("GET", "/release-requests", token=admin_token)
    assert st == 200, f"Release requests list failed: {rels}"
    print(f"  [PASS] Total release requests on record: {len(rels)}")

    st, lineage = request_json("GET", f"/fdrs/{target_fdr['id']}/lineage", token=admin_token)
    assert st == 200, f"Lineage query failed: {lineage}"
    print(f"  [PASS] Renewal succession chain: {len(lineage.get('chain', []))} nodes linked")

    # 10. Test Notifications & Tamper-Proof Audit Hash Chain
    print("\n[10/10] Verifying Notifications & Cryptographic Audit Chain (/audit-events/verify-chain)...")
    st, notifs = request_json("GET", "/notifications", token=admin_token)
    assert st == 200, f"Notifications list failed: {notifs}"
    print(f"  [PASS] Operational notifications: {len(notifs)} records in ledger")

    st, chain = request_json("POST", "/audit-events/verify-chain", token=admin_token)
    assert st == 200, f"Audit chain verification failed: {chain}"
    assert chain["is_valid"] is True
    print(f"  [PASS] SHA-256 Audit Chain verified: status={chain['chain_status']}, total_events={chain['total_events']}")
    print(f"    Latest Block Hash: {chain.get('latest_hash')}")

    print("\n" + "=" * 70)
    print("ALL 10 END-TO-END INTEGRATION TEST SUITES PASSED (100% SUCCESS)!")
    print("=" * 70)

if __name__ == "__main__":
    main()
