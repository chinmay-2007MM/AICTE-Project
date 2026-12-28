<img width="1917" height="1090" alt="Screenshot 2026-10-31 040932" src="https://github.com/user-attachments/assets/d0cc2d88-072f-401e-87b5-28e0f02c6203" />
<img width="1441" height="1032" alt="Screenshot 2026-10-31 091912" src="https://github.com/user-attachments/assets/14692a83-3cdd-4dc4-ad04-533991e014cf" />
<img width="1443" height="1030" alt="Screenshot 2026-10-31 091934" src="https://github.com/user-attachments/assets/31a79d6e-1cc7-4f16-adec-6d79849942b9" />

# AICTE Security Deposit & FDR Management Portal — Backend

**SIH Problem Statement:** SIH 26265 / SIH2026 — AICTE Security Deposit and Fixed Deposit Receipt Management Portal  
**System Scope:** Strictly Backend Only (FastAPI + PostgreSQL + SQLAlchemy 2.x + Alembic + Docker Compose)

---

## 1. System Overview

This service provides the core backend for the AICTE Security Deposit & FDR Management Portal, automating the intake, verification, tracking, renewal, release, and auditing of institutional FDR instruments pledged to the Member Secretary, AICTE.

### Key Capabilities
- **Authentication & RBAC:** Multi-tenant stakeholder role-based access control (`INSTITUTION_STAFF`, `VERIFICATION_OFFICER`, `APPROVAL_OFFICER`, `SYSTEM_ADMIN`, `AUDITOR`).
- **FDR Lifecycle Registry:** Complete multi-dimensional state transitions (`DRAFT`, `SUBMITTED`, `ACTIVE`, `EXPIRING`, `MATURED`, `RELEASE_REQUESTED`, `RELEASED`, `FORFEITED`, `REPLACED`).
- **Document & Evidence Vault:** Secure PDF upload with MIME validation, SHA-256 fingerprinting, directory traversal containment, and heuristic OCR field extraction.
- **Simulated CBS Bank Verification Adapter:** Multi-scenario bank verification simulator (`MATCH`, `MISMATCH`, `EXPIRED`, `UNAVAILABLE`) explicitly labeled `SIMULATED BANK API — SYNTHETIC DATA`.
- **Discrepancy Lifecycle & Policy Engine:** Cross-checks OCR extraction vs submitted values; enforces separation of duties (SoD) and prevents release when critical discrepancies remain open.
- **Renewal & Lineage Tracking:** Backward and forward FDR replacement chains with cycle prevention.
- **Idempotent Maturity Alerts:** Pre-maturity notification scheduler (90, 60, 30 days) and automated maturity status triggers.
- **Operational Reporting & Safe CSV Export:** Institution and system-wide inventory breakdowns with CWE-1236 CSV formula injection sanitization.
- **Cryptographic Audit Chain:** SHA-256 hash-chained event logs with deterministic payload canonicalization and automated tamper-detection verifier.

---

## 2. Quick Start with Docker Compose

### Prerequisites
- Docker Desktop with Docker Compose v2+
- Ports 8000 (FastAPI) and 5432 (PostgreSQL) available

### Step 2.1: Configure Environment
```powershell
Copy-Item .env.example .env
```

### Step 2.2: Launch PostgreSQL & Backend Services
```powershell
docker compose up --build -d
```
Verify that both containers (`aicte_fdr_backend` and `aicte_fdr_db`) report `(healthy)`:
```powershell
docker compose ps
```

### Step 2.3: Seed Demo Stakeholders and Institutions
```powershell
docker compose run --rm -e PYTHONPATH=/app backend python -m scripts.seed_demo_data
```

Seeded credentials (Password for all: `Admin@123456`, `Staff@123456`, etc.):
- `admin@aicte.gov.in` (`SYSTEM_ADMIN`)
- `verifier@aicte.gov.in` (`VERIFICATION_OFFICER`)
- `approver@aicte.gov.in` (`APPROVAL_OFFICER`)
- `auditor@aicte.gov.in` (`AUDITOR`)
- `staff@coep.ac.in` (`INSTITUTION_STAFF` - COEP Technological University)
- `staff@vjti.ac.in` (`INSTITUTION_STAFF` - VJTI Mumbai)

---

## 3. Running Test Suite

Execute the complete 44-test backend regression suite inside the clean container environment:
```powershell
docker compose run --rm backend pytest tests/ -v
```

All 44 tests cover:
- Health & readiness probes (`test_health.py`)
- Configuration & CORS parser (`test_config.py`)
- Domain models & database constraints (`test_models.py`)
- JWT authentication & RBAC gates (`test_auth_api.py`)
- FDR intake, duplicate prevention, and lifecycle state transitions (`test_fdrs_api.py`)
- Document uploads, path containment, and OCR discrepancy extraction (`test_documents_and_ocr.py`)
- Bank verification adapter, discrepancy resolution, and separation of duties (`test_verification_and_policy.py`)
- Renewal lineage, cycle detection, idempotent alerts, and CSV sanitization (`test_renewals_and_alerts.py`)
- Tamper-evident cryptographic audit hash chain (`test_audit_chain.py`)

---

## 4. API Endpoints Reference

Interactive OpenAPI documentation is live at: [http://localhost:8000/docs](http://localhost:8000/docs)

### Health
- `GET /health` — Application liveness check
- `GET /health/ready` — PostgreSQL database connectivity readiness check

### Authentication & Stakeholders
- `POST /api/v1/auth/login` — Authenticate and receive signed JWT
- `GET /api/v1/auth/me` — Authenticated stakeholder profile
- `POST /api/v1/auth/register` — Admin-only stakeholder onboarding
- `GET /api/v1/institutions` — List educational institutions
- `POST /api/v1/institutions` — Register institution (`SYSTEM_ADMIN`)

### FDR Management
- `POST /api/v1/fdrs/validate` — Validate draft FDR before submission
- `POST /api/v1/fdrs` — Create FDR draft
- `GET /api/v1/fdrs` — Search / list FDRs (scoped by institution)
- `GET /api/v1/fdrs/{id}` — Retrieve FDR details
- `PUT /api/v1/fdrs/{id}` — Update FDR (drafts only)
- `POST /api/v1/fdrs/{id}/submit` — Submit FDR for review
- `POST /api/v1/fdrs/{id}/activate` — Approve & mark active
- `POST /api/v1/fdrs/{id}/forfeit` — Forfeit FDR to AICTE account

### Documents & Document Extraction Pipeline (Phase 5)
- `POST /api/v1/fdrs/{fdr_id}/documents` — Securely upload FDR receipt PDF/Image with magic-byte validation, cryptographic SHA-256 fingerprinting, staged extraction, and automatic discrepancy detection.
- `GET /api/v1/fdrs/{fdr_id}/documents` — List uploaded FDR documents.
- `GET /api/v1/fdrs/{fdr_id}/documents/{document_id}/download` — Private streaming download with institution-scoping and path containment.
- `GET /api/v1/fdrs/{fdr_id}/documents/{document_id}/extractions` — Retrieve candidate OCR fields, field-level confidence ratings, evidence snippets, and processing diagnostics.
- `POST /api/v1/fdrs/{fdr_id}/documents/{document_id}/extract` — Idempotently reprocess extraction on an existing document and synchronize discrepancies.

---

## 5. Document Extraction & OCR Architecture (IBM Docling + Multi-Stage Pipeline)

The portal implements an evidence-linked, multi-stage document processing pipeline anchored by **IBM Docling** (`docling-parse` layout-aware C++ engine and `docling-core` document models):

```mermaid
graph TD
    Upload[Document Upload / PDF or Image] --> Safety[Stage 1: Safety & Magic-Byte Guard]
    Safety --> DoclingDL{Deep Learning Docling Available?}
    DoclingDL -->|Yes: Full Models Loaded| DLConverter[Stage 2: IBM Docling DocumentConverter]
    DoclingDL -->|No: Standard Runtime| DoclingParse[Stage 3b: IBM Docling Parse C++ Engine]
    DoclingParse -->|Cells & Markdown Extracted| Struct[Stage 4: 16-Field Extraction & Provenance]
    DLConverter --> Struct
    DoclingParse -->|Scanned / Zero Embedded Text| TesseractOCR[Stage 3: Raster Tesseract OCR]
    TesseractOCR --> Struct
    Safety -->|JPEG / PNG Image| TesseractOCR
    DoclingParse -->|Legacy / Corrupt Stream| FallbackStream[Stage 5: Heuristic Stream Fallback]
    FallbackStream --> Struct
    Struct --> Calibration[Stage 6: Field Confidence & Review Calibration]
    Calibration --> Discrepancy[Stage 7: Discrepancy Reconciliation vs Declared FDR]
    Discrepancy --> Audit[Stage 8: Tamper-Evident Audit Event]
```

### Staged Processing Pipeline
1. **Stage 1: Safety & Limit Guard**:
   - Magic-byte validation (`%PDF-`, `\xFF\xD8\xFF`, `\x89PNG`) prevents extension spoofing.
   - Enforces `MAX_UPLOAD_SIZE_BYTES` (default 10 MB) and `OCR_MAX_PAGES` (default 10 pages).
   - Detects password-protected / encrypted PDFs (`FileNotDecryptedError`) safely.
2. **Stage 2: IBM Docling Deep Learning Converter (Optional / GPU runtime)**:
   - When PyTorch/Transformers dependencies and models are loaded, invokes `DocumentConverter` with `PdfPipelineOptions(do_ocr=True, do_table_structure=True)`.
3. **Stage 3b: IBM Docling Parse C++ Layout-Aware Engine (Default high-speed backend)**:
   - Uses `ThreadedDoclingParseDocumentBackend` (`docling-parse` + `docling-core`) to execute layout-aware parsing without massive PyTorch weights.
   - Extracts bounding boxes, text cells, reading order, and tabular structures at ~8 ms per document.
   - **Fixes the prior blank candidate fields bug:** Preserves tabular alignment so bank certificate column headers (e.g. "Deposit Amount", "Maturity Date") remain adjacent to their corresponding cell values instead of being scrambled in font-order stream flattening.
4. **Stage 3: Scanned Document & Image OCR Fallback**:
   - Local Tesseract OCR via `pytesseract` and `Pillow`.
   - If Tesseract is not installed on the host/container, the pipeline records a clear diagnostic `OCR_UNAVAILABLE` status without crashing the API.
5. **Stage 4: 16-Field Structured Information Extraction**:
   - Extracts 16 key FDR parameters with normalized values, evidence snippets, and confidence:
     `bank_name`, `branch_name`, `ifsc_code`, `fdr_number`, `principal_amount`, `currency`, `issue_date`, `maturity_date`, `interest_rate`, `tenure_months`, `joint_with_aicte`, `beneficiary`, `account_number`, `doc_type`, `nominee`, `remarks`.
   - Normalizes Indian numbering systems (e.g., `INR 25,00,000.00` -> `2500000.00`).
   - Preserves leading zeros on account/FDR numbers (`00000049281726`).
   - Enforces strict chronological order (`maturity_date >= issue_date`).
6. **Stage 5: Calibrated Confidence & Human Review Routing**:
   - Composite document confidence (0.00 to 1.00) weighted by critical fields:
     - FDR Number: 30% weight
     - Principal Amount: 30% weight
     - Bank Name: 20% weight
     - Dates (Issue & Maturity): 10% weight each
   - Review classifications: `CONFIDENT` (>= 0.80), `NEEDS_REVIEW` (< 0.80), `AMBIGUOUS_FIELD_VALUE`, `OCR_UNAVAILABLE`, or `FAILED`.
   - Missing or ambiguous fields remain `None`; the pipeline **never fabricates data**.
7. **Stage 6: Discrepancy Reconciliation Engine**:
   - Cross-checks extracted candidate fields against institution-submitted FDR form values.
   - Idempotently creates or updates `Discrepancy` records (`CRITICAL` for amount/number/bank, `WARNING` for maturity date/beneficiary).
   - Prevents duplicate discrepancy rows upon re-extraction or repeated uploads.
8. **Strict Financial Guardrail**:
   - **OCR extraction is preliminary evidence, not bank proof.**
   - OCR **never** automatically activates, approves, releases, or marks an FDR as bank-verified (`fdr.status` and `source_verification_status` remain unchanged).

### OCR Configuration Settings (`.env`)
| Variable | Default | Description |
| :--- | :--- | :--- |
| `OCR_ENABLED` | `True` | Master toggle to enable/disable OCR execution |
| `OCR_ENGINE` | `ibm-docling` | Primary extraction engine (`ibm-docling` with `tesseract` fallback) |
| `OCR_MAX_PAGES` | `10` | Maximum pages processed per document to prevent DoS |
| `OCR_TIMEOUT_SECONDS` | `15` | Execution timeout limit for page-level OCR |
| `OCR_TESSERACT_CMD` | `None` | Optional custom binary path (e.g. `C:\Program Files\Tesseract-OCR\tesseract.exe`) |

### Troubleshooting & OCR Limitations
- **Tesseract binary not installed:** If `pytesseract.TesseractNotFoundError` occurs, the application records `"ocr_status": "OCR_UNAVAILABLE"` in extraction diagnostics and flags the document for manual review (`IN_REVIEW`).
- **Encrypted / Password-Protected PDF:** Files with password protection cannot be parsed and receive an `"ENCRYPTED"` diagnostic warning; institutions must submit unencrypted records.
- **Date Ordering Errors:** If a document indicates a maturity date earlier than the issue date (`maturity_date < issue_date`), a diagnostic warning is appended to `extracted_fields["_metadata"]["diagnostics"]["warnings"]`.
- **Low-Quality Scans / Poor Lighting:** Documents with degraded resolution will receive a `NEEDS_REVIEW` status and require officer verification via the Verification Workbench.
- **Ambiguous Date Formats:** Formats such as `05/06/2025` where the day and month cannot be unambiguously distinguished from surrounding context are flagged for manual verification.

---

## 6. Bank Verification Integration Architecture (Phase 6)

The portal implements an integration-ready, multi-provider banking verification architecture designed to bridge the existing deterministic simulator with authorized Scheduled Commercial Bank APIs and official testing sandboxes.
```mermaid
graph TD
    Trigger["Verify Trigger / POST /api/v1/fdrs/{id}/verify"] --> RowLock["Acquire PostgreSQL Row Lock (with_for_update)"]
    RowLock --> Router{"Provider Dispatcher"}
    Router -->|"SIMULATED Mode"| MockProvider["SimulatedBankProvider"]
    Router -->|"SANDBOX / LIVE Mode"| HttpGateway["ConfigurableHttpBankProvider"]
    
    MockProvider --> Banner["Attach SIMULATION_BANNER disclaimer"]
    Banner --> Guard1["Enforce is_confirmed=False & SIMULATED_MATCH"]
    
    HttpGateway --> NetCheck{"HTTP / Network Status"}
    NetCheck -->|"Timeout / Connect Error"| Unavail["Map to UNAVAILABLE/TIMEOUT (503/504)"]
    NetCheck -->|"429 Rate Limit"| Throttled["Map to RATE_LIMITED (429)"]
    NetCheck -->|"401/403 Auth Error"| Unauthorized["Map to UNAUTHORIZED (401)"]
    NetCheck -->|"Malformed JSON / Schema Error"| Malformed["Map to SCHEMA_ERROR (502)"]
    NetCheck -->|"200 Valid Confirmation"| LiveConfirm["Set SOURCE_CONFIRMED & Record cbs_reference_id"]
    
    Guard1 --> StateTransition["Atomic FDR State & Discrepancy Update"]
    Unavail --> StateTransition
    Throttled --> StateTransition
    Unauthorized --> StateTransition
    Malformed --> StateTransition
    LiveConfirm --> StateTransition
    
    StateTransition --> Audit["Sanitized Tamper-Evident Audit Event"]
```


### Core Invariants & Strict Financial Guardrails

1. **Simulated vs. Genuine Bank Verification Distinction**:
   - Simulated outcomes **never** count as legally binding Core Banking System (CBS) confirmations.
   - All simulated responses are explicitly flagged with `mode = "SIMULATED"` and the visible banner:  
     `"SIMULATED BANK API — SYNTHETIC DATA"`.
   - Simulation responses enforce `is_confirmed = False` and set instrument status to `SIMULATED_MATCH` or `SIMULATED_MISMATCH`. They **never** set `SOURCE_CONFIRMED`.
   - Simulation **never** triggers automated financial approval, activation, or release of an instrument.

2. **Zero False Confirmations (Fail-Safe Failure Behavior)**:
   - Network dropouts, socket timeouts (504), rate limit throttling (429), authentication rejections (401), CBS server errors (500/503), or unparseable non-JSON payloads (502) are **never** treated as successful verification.
   - Any failure safely marks instrument status as `SOURCE_UNAVAILABLE` with clear diagnostic logs, keeping the instrument under verification review without risk of erroneous deposit release.

3. **Concurrency & Idempotency Protection**:
   - Verification checks execute under row-level database locks (`select(...).with_for_update()`) to prevent race conditions during concurrent user submissions.
   - Repeated verification checks update existing `OPEN` discrepancies rather than generating duplicate conflicting discrepancy rows.
   - Every verification execution records a distinct, immutable `VerificationCheck` audit record.

4. **Secret Sanitization & Audit Integrity**:
   - Provider credentials (`BANK_API_KEY`, `BANK_API_CLIENT_SECRET`) are stored in environment variables and never committed to version control.
   - Audit trail records capture provider provenance, outcome codes, and timestamps, but strictly exclude API keys, client secrets, and authorization headers.

### Provider Configuration Variables (`.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `BANK_PROVIDER_TYPE` | `SIMULATED` | Active provider: `SIMULATED`, `SANDBOX`, or `HTTP_REST` |
| `BANK_API_BASE_URL` | `""` | Base URL for authorized Bank Core Banking Gateway or Sandbox |
| `BANK_API_KEY` | `""` | API Key or Bearer token for CBS gateway authentication |
| `BANK_API_CLIENT_ID` | `""` | OAuth2 Client ID for banking gateway |
| `BANK_API_CLIENT_SECRET` | `""` | OAuth2 Client Secret for banking gateway |
| `BANK_API_TIMEOUT_SECONDS` | `10` | Hard timeout limit for CBS network requests (seconds) |
| `BANK_API_MAX_RETRIES` | `3` | Maximum retry attempts for transient gateway timeouts |

### Supported Scheduled Commercial Banks & Live Integration Prerequisites

The portal maintains a diagnostic endpoint (`GET /api/v1/verifications/provider-status`) detailing active adapter status, supported Scheduled Commercial Banks (State Bank of India, Punjab National Bank, Canara Bank, Bank of Baroda, HDFC Bank, ICICI Bank, Axis Bank, etc.), and prerequisites required before live production onboarding:

1. **Formal MoU / Data-Exchange Agreement**: Signed bilateral data-sharing framework with partner Scheduled Commercial Banks or RBI Account Aggregator framework.
2. **Authorized CBS API Endpoint**: Core Banking System (CBS) REST/SOAP endpoint accessible over secure leased line or mutual-TLS VPN tunnel.
3. **Provisioned Sandbox Credentials**: Dedicated test credentials (`CLIENT_ID`, `CLIENT_SECRET`, or `X-API-KEY`) with pre-registered test deposit instrument numbers.
4. **Asynchronous Webhooks**: Callbacks for real-time encumbrance, lien-marking, and maturity status updates.
5. **Dual-Control Approval Policy**: Mandatory maker-checker separation of duties before any external discharge or liquidation message is dispatched.

---

## 7. Reliable Email/SMS Notifications & Operational Delivery (Phase 7)

The portal implements a database-backed, reliable notification subsystem for institutional maturity reminders, discrepancy alerts, and operational event delivery across Email and SMS channels.

```mermaid
graph TD
    Trigger[Maturity Scan / Operational Event Trigger] --> Recipient[Resolve & Validate Recipients]
    Recipient --> Idem[Generate Deterministic Idempotency Key]
    Idem --> DB[(Persist in notifications Table as QUEUED)]
    
    DB --> Lock[Acquire Row Lock with_for_update]
    Lock --> ChannelRouter{Channel Dispatcher}
    
    ChannelRouter -->|EMAIL| EmailProv[Email Provider: Mock / SMTP]
    ChannelRouter -->|SMS| SMSProv[SMS Provider: Mock / Gov HTTP Gateway]
    
    EmailProv --> ResultCheck{Delivery Status}
    SMSProv --> ResultCheck
    
    ResultCheck -->|Success: Mock Mode| Simulated[Mark SIMULATED & Save Reference]
    ResultCheck -->|Success: Real Mode| Delivered[Mark DELIVERED & Set sent_at]
    ResultCheck -->|Transient Error: Timeout/429| Backoff[Exponential Backoff: Set next_retry_at & ATTEMPTED]
    ResultCheck -->|Permanent Error / Max Retries Exceeded| Failed[Mark FAILED & Record error_code]
    
    Simulated --> Audit[Sanitized Audit Event Log]
    Delivered --> Audit
    Backoff --> Audit
    Failed --> Audit
```

### Core Architecture & Invariants

1. **Pluggable Provider Abstraction**:
   - **Email**: `MockEmailProvider` (local development/tests, labeled `SIMULATED`) and `ConfigurableSmtpEmailProvider` (staging/production).
   - **SMS**: `MockSMSProvider` (local development/tests, masked phone number) and `ConfigurableHttpSMSProvider` (REST API connector for CDAC, Gov SMS Gateway, or Twilio).
   - **Mock Delivery Transparency**: Mock providers explicitly output `status = "SIMULATED"` and attach a visible banner disclaimer (`SIMULATED EMAIL/SMS DISPATCH`). Mock outcomes are **never** reported as real deliveries.
   - **Safe Unconfigured Fallback**: If an external provider is selected without credentials, it returns `PROVIDER_NOT_CONFIGURED` (status: `FAILED`, non-transient) without crashing.

2. **Database-Backed Reliability & Backend Restart Recovery**:
   - Notifications are persisted in PostgreSQL before transmission.
   - Any backend restart automatically recovers queued or retryable notifications upon the next scheduled or triggered batch sweep (`POST /api/v1/notifications/process-batch`).
   - No external broker dependencies (e.g. Redis, Celery, or RabbitMQ) are required.

3. **Strict Idempotency & Deduplication**:
   - Each notification carries a unique, deterministic `idempotency_key` based on `hashlib.sha256(f"{channel}:{event_type}:{fdr_id}:{recipient}")`.
   - Repeated scheduler runs (e.g., executing the maturity alert scan multiple times in succession) create zero duplicate emails or SMS messages.

4. **Bounded Retries & Exponential Backoff**:
   - Transient network timeouts, socket disconnects, and HTTP 429 rate limits trigger exponential backoff:  
    $$\text{delay} = \text{NOTIFICATION\_RETRY\_BACKOFF\_SECONDS} \times 2^{(\text{attempt} - 1)}$$
   - Retries are strictly bounded by `NOTIFICATION_MAX_RETRIES` (default: 3). Upon exhaustion, the notification transitions to `FAILED` and `next_retry_at` is cleared to prevent infinite loops.
   - Permanent failures (such as malformed email syntax or unreachable phone numbers) fail immediately with `error_code = "INVALID_RECIPIENT"` without wasting retries.

5. **Security, Privacy & SMS Content Masking**:
   - Phone numbers and email addresses are normalized into standard formats (E.164 / +91 format for mobile).
   - Sensitive FDR numbers are automatically masked in SMS messages (e.g. `***1234`).
   - Passwords, API keys, and bearer tokens are strictly redacted from logs, notification bodies, and audit records.
   - Institutional staff can only inspect notifications belonging to their institution; cross-tenant access is blocked with HTTP 403.

### Notification Configuration Variables (`.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `EMAIL_PROVIDER_TYPE` | `MOCK` | Active email provider: `MOCK` or `SMTP` |
| `EMAIL_SMTP_HOST` | `""` | SMTP relay server host (e.g. `smtp.gov.in` or `smtp.gmail.com`) |
| `EMAIL_SMTP_PORT` | `587` | SMTP server port |
| `EMAIL_SMTP_USER` | `""` | SMTP authentication username |
| `EMAIL_SMTP_PASSWORD` | `""` | SMTP authentication password |
| `EMAIL_FROM_ADDRESS` | `fdr-portal@aicte-india.org` | Official sender email address |
| `SMS_PROVIDER_TYPE` | `MOCK` | Active SMS provider: `MOCK` or `HTTP_REST` |
| `SMS_API_BASE_URL` | `""` | Base URL for authorized Gov SMS or CDAC gateway |
| `SMS_API_KEY` | `""` | API Key / Bearer token for SMS gateway authentication |
| `SMS_SENDER_ID` | `AICTEF` | Registered 6-character DLT sender header |
| `NOTIFICATION_MAX_RETRIES` | `3` | Maximum retry attempts for transient delivery failures |
| `NOTIFICATION_RETRY_BACKOFF_SECONDS` | `300` | Base exponential backoff interval in seconds (5 min) |

---

## 8. Complete API Endpoints Reference

Interactive OpenAPI documentation is live at: [http://localhost:8000/docs](http://localhost:8000/docs)

### Health & Diagnostics
- `GET /health` — Application liveness check
- `GET /health/ready` — PostgreSQL database connectivity readiness check
- `GET /api/v1/verifications/provider-status` — Bank verification provider status & live integration readiness diagnostics
- `GET /api/v1/notifications/provider-status` — Notification providers (Email/SMS) health and simulation diagnostics

### Authentication & Stakeholders
- `POST /api/v1/auth/login` — Authenticate and receive signed JWT
- `GET /api/v1/auth/me` — Authenticated stakeholder profile
- `POST /api/v1/auth/register` — Admin-only stakeholder onboarding
- `GET /api/v1/institutions` — List educational institutions
- `POST /api/v1/institutions` — Register institution (`SYSTEM_ADMIN`)

### FDR Management
- `POST /api/v1/fdrs/validate` — Validate draft FDR before submission
- `POST /api/v1/fdrs` — Create FDR draft
- `GET /api/v1/fdrs` — Search / list FDRs (scoped by institution)
- `GET /api/v1/fdrs/{id}` — Retrieve FDR details
- `PUT /api/v1/fdrs/{id}` — Update FDR (drafts only)
- `POST /api/v1/fdrs/{id}/submit` — Submit FDR for review
- `POST /api/v1/fdrs/{id}/activate` — Approve & mark active
- `POST /api/v1/fdrs/{id}/forfeit` — Forfeit FDR to AICTE account

### Documents & Extraction Pipeline (Phase 5)
- `POST /api/v1/fdrs/{fdr_id}/documents` — Securely upload FDR receipt PDF/Image with magic-byte validation, cryptographic SHA-256 fingerprinting, staged extraction, and automatic discrepancy detection.
- `GET /api/v1/fdrs/{fdr_id}/documents` — List uploaded FDR documents.
- `GET /api/v1/fdrs/{fdr_id}/documents/{document_id}/download` — Private streaming download with institution-scoping and path containment.
- `GET /api/v1/fdrs/{fdr_id}/documents/{document_id}/extractions` — Retrieve candidate OCR fields, field-level confidence ratings, evidence snippets, and processing diagnostics.
- `POST /api/v1/fdrs/{fdr_id}/documents/{document_id}/extract` — Idempotently reprocess extraction on an existing document and synchronize discrepancies.

### Bank Verification & Discrepancy Engine (Phase 6)
- `POST /api/v1/fdrs/{id}/verify` — Execute bank verification against configured provider (Simulated, Sandbox, or HTTP REST Gateway) with concurrency locking and fail-safe guardrails.
- `POST /api/v1/fdrs/{id}/verify/simulate` — Execute simulated bank CBS verification with scenario selection (`MATCH`, `MISMATCH`, `EXPIRED`, `UNAVAILABLE`, `TIMEOUT`, `RATE_LIMITED`).
- `GET /api/v1/fdrs/{id}/verifications` — Audit log history of bank verification checks for an instrument.
- `GET /api/v1/fdrs/{id}/discrepancies` — List open and resolved discrepancies for an FDR.
- `POST /api/v1/discrepancies/{id}/resolve` — Resolve or waive discrepancy with mandatory justification.

### Notifications & Event Delivery (Phase 7)
- `GET /api/v1/notifications` — List notification records with filtering (`channel`, `status`, `fdr_id`), pagination, and institution isolation.
- `GET /api/v1/notifications/{id}` — Inspect notification delivery details, sanitized response, and attempt history.
- `POST /api/v1/notifications/{id}/retry` — Manually retry an eligible failed notification with audit logging (Officer/Admin only).
- `POST /api/v1/notifications/process-batch` — Trigger a batch dispatch sweep for queued and retryable notifications under row-level database locks.
- `GET /api/v1/notifications/provider-status` — Probe active Email and SMS connector diagnostics.

### Release & Refund Workflow
- `POST /api/v1/fdrs/{id}/release-requests` — Submit formal release request
- `GET /api/v1/release-requests` — List pending release requests
- `POST /api/v1/release-requests/{id}/decision` — Approve / reject release (SoD enforced)
- `POST /api/v1/release-requests/{id}/complete` — Mark release executed

### Renewals & Lineage
- `POST /api/v1/fdrs/{id}/renew` — Link successor FDR with cycle detection
- `GET /api/v1/fdrs/{id}/lineage` — Fetch full renewal history tree

### Alerts & Reports
- `POST /api/v1/alerts/run-check` — Idempotent scan for maturing instruments and automatic dispatch of operational reminder notifications
- `GET /api/v1/alerts` — List generated maturity alerts
- `GET /api/v1/reports/inventory` — Portfolio valuation & status distribution
- `GET /api/v1/reports/expiring` — Instruments maturing within given days
- `GET /api/v1/reports/export/fdrs.csv` — CWE-1236 safe CSV export

### Cryptographic Audit
- `GET /api/v1/audit-events` — Search tamper-evident audit records
- `POST /api/v1/audit-events/verify-chain` — Cryptographically verify hash chain integrity

---

## 10. Open Policy Agent (OPA) & Stoplight Prism Integration

### A. Open Policy Agent (OPA v0.68.0)
- **Engine Deployment:** Official `openpolicyagent/opa:0.68.0-static` running on port `8181` inside `aicte_fdr_opa`.
- **Policy as Code:** High-performance compiled Rego v1 modules (`import rego.v1`) for:
  - `FDR_SUBMISSION`: Minimum principal amounts, deposit tenures, and institutional eligibility rules.
  - `BANK_VERIFICATION`: Automated reconciliation rules, discrepancy counts, and mandatory AICTE lien marking.
- **Fail-Closed Security:** Configured with `OPA_FAIL_CLOSED=True`. Any communication timeout or unparseable policy halts protected operations safely.
- **Separation of Duties (SoD):** Enforces that policy authors cannot approve their own policies (`403 Forbidden`). Only distinct Approval Officers or System Admins can review and activate versions.

### B. OpenAPI 3.1.0 Specification & Stoplight Prism v5
- **Canonical Specification:** Maintained at [openapi/bank-verification-api.yaml](file:///d:/FDR-Backend/openapi/bank-verification-api.yaml) defining:
  - `POST /v1/fdr-verifications`: Primary core banking FDR verification endpoint.
  - `GET /v1/fdr-verifications/{request_id}`: Verification query and audit reference endpoint.
  - `GET /health`: Core banking gateway health check probe.
- **Prism Mock Engine:** Dedicated Stoplight Prism v5 container (`aicte_fdr_prism`) running on port `4010` binding to internal network `fdr_network`.
- **Deterministic Mock Scenarios (Prefer Header Driven):**
  1. `MATCH`: Successful verification against CBS registry (`Prefer: example=matching_fdr`).
  2. `MISMATCH_AMOUNT`: Principal deposit amount mismatch (`Prefer: example=mismatch_amount`).
  3. `MISMATCH_IDENTIFIER`: Branch IFSC code mismatch; lien not marked (`Prefer: example=mismatch_identifier`).
  4. `MISMATCH_DATE`: Maturity date and tenure mismatch (`Prefer: example=mismatch_date`).
  5. `EXPIRED`: Matured and liquidated deposit (`Prefer: example=expired_deposit`).
  6. `UNSUPPORTED_FIELDS`: Confirmed instrument with unsupported secondary subfields (`Prefer: example=unsupported_fields`).
  7. `NOT_FOUND`: Instrument not located in core banking (`Prefer: code=404`).
  8. `UNAVAILABLE`: Core banking system offline (`Prefer: code=503`).
  9. `RATE_LIMITED`: Core banking gateway quota exceeded (`Prefer: code=429`).
  10. `TIMEOUT`: Gateway read timeout (`Prefer: code=504`).
- **Unified Field Comparison:** Shared `compare_fdr_with_bank_response` logic ensures that Prism mock simulation, sandbox, and production HTTP connectors apply identical reconciliation and discrepancy detection.
- **Simulation Transparency:** All simulated responses are visibly marked with `STOPLIGHT PRISM SIMULATED BANK API — SYNTHETIC DATA` and `is_confirmed = False`.

---

## 11. Test Suite Coverage & Verification

Execute all contract, bank verification, and OPA policy tests:
```powershell
docker exec aicte_fdr_backend pytest tests/test_openapi_prism_contract.py tests/test_phase6_bank_verification.py tests/test_opa_policies.py -v
```

Execute all automated tests inside the container:
```powershell
docker exec aicte_fdr_backend pytest -v --tb=short
```

Run only the Phase 8 Docling fixtures & document extraction test suite:
```powershell
docker exec aicte_fdr_backend pytest tests/test_phase8_docling_fixtures.py -v
```

Execute the empirical accuracy evaluation benchmark across all 14 synthetic FDR test fixtures:
```powershell
docker exec aicte_fdr_backend python scripts/evaluate_extraction_accuracy.py
```

### Coverage (111 passing tests)
- **Phase 0–1 Foundation & Security (12 tests):** JWT auth, RBAC, settings validation, CORS parsing.
- **Phase 2 Domain Models & Workflows (32 tests):** Unique constraints, composite bank rules, deposit dates, document storage, simulated CBS verification, release SoD, cycle-free renewals, idempotent alerts, CSV formula injection sanitization.
- **Phase 3 Hardening & Concurrency (11 tests):** Auditor write rejection, MIME spoofing prevention, zero-discrepancy activation gates, advisory locks on concurrent hash chain appends, rate limiting.
- **Phase 5 Production OCR & Extraction (10 tests):** Digital PDF parsing, scanned image OCR fallback, discrepancy detection, missing field handling without fabrication, invalid date ordering warnings, corrupted/encrypted document safety, OCR unavailable graceful handling, idempotent re-extraction, tenant isolation, and financial approval guardrails.
- **Phase 6 Bank Verification Integration Readiness (13 tests):** Provider diagnostic status, simulated match financial guardrail, discrepancy creation on mismatch/expired, bank unavailable fail-safe rule, gateway timeout and rate limit mapping, unconfigured provider safety, network failure safety, malformed JSON handling, authorized sandbox confirmation flow, concurrency and idempotency, RBAC/institution isolation, and zero-secret audit logging.
- **Phase 7 Reliable Notifications & Operational Delivery (13 tests):** Mock email and SMS delivery transparency, missing provider configuration safety, transient failure exponential backoff scheduling, bounded retry limits, permanent failure on invalid recipients, idempotency under repeated enqueueing, batch processor restart recovery, 90/60/30-day maturity reminders eligibility and deduplication, ineligible FDR filtering, multi-tenant institution isolation, manual retry RBAC, sanitized SMS body masking, and diagnostic provider status endpoints.
- **Phase 8 IBM Docling Document Extraction Pipeline (20 tests):**
  1. Digital PDF extraction with IBM Docling layout engine (`test_01_digital_pdf_extractable_text`).
  2. Scanned PDF raster handling and OCR fallback (`test_02_scanned_pdf_requiring_ocr`).
  3. Valid synthetic FDR document field extraction (`test_03_valid_synthetic_fdr_document`).
  4. Image-based document extraction (`test_04_image_based_document`).
  5. Missing FDR number detection without fabrication (`test_05_missing_fdr_number`).
  6. Missing amount handling (`test_06_missing_amount`).
  7. Ambiguous date format handling (`test_07_ambiguous_date_formats`).
  8. Conflicting principal and maturity amount segregation (`test_08_conflicting_principal_and_maturity_amounts`).
  9. Incorrect bank / beneficiary discrepancy flagging (`test_09_incorrect_bank_or_beneficiary`).
  10. Low-quality scan review routing (`test_10_low_quality_scan`).
  11. Blank / unreadable document detection (`test_11_blank_or_unreadable_document`).
  12. Corrupt PDF rejection without crashing (`test_12_corrupt_pdf`).
  13. Unsupported file type rejection (`test_13_unsupported_file_type`).
  14. Oversized file boundary rejection (`test_14_oversized_file`).
  15. Multi-page document extraction and page provenance (`test_15_multi_page_document`).
  16. Repeated processing idempotency and duplicate prevention (`test_16_repeated_processing_and_duplicate_discrepancies`).
  17. Multi-tenant document and extraction access isolation (`test_17_tenant_isolation`).
  18. Manual review correction and immutable audit trail (`test_18_manual_corrections_and_audit_history`).
  19. Extraction timeout and backend failure resilience (`test_19_extraction_timeout_or_backend_failure`).
  20. Backward regression test for existing OCR pipeline (`test_20_regression_existing_ocr_pipeline`).


