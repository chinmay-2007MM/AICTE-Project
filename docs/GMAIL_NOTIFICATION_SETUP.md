# FDRPravah — Real Gmail Email Delivery Setup & SIH Live Demonstration Guide

This document provides a step-by-step walkthrough for configuring **real email delivery** in FDRPravah using the official **Google Gmail API v1 (OAuth 2.0)**.

---

## 1. System Architecture & Security Principles

```
                  ┌──────────────────────────────────────────────┐
                  │           FDRPravah Backend (FastAPI)        │
                  │                                              │
                  │  ┌─────────────────┐    ┌─────────────────┐  │
                  │  │ Notification    │───>│ Email Template  │  │
                  │  │ Service         │    │ Service (MIME)  │  │
                  │  └────────┬────────┘    └─────────────────┘  │
                  │           │                                  │
                  │  ┌────────▼────────┐                         │
                  │  │ Google Gmail API│                         │
                  │  │ Provider Adapter│                         │
                  │  └────────┬────────┘                         │
                  └───────────┼──────────────────────────────────┘
                              │ HTTPS (OAuth 2.0 Bearer Token)
                              ▼
                  ┌──────────────────────┐
                  │ Google Gmail API v1  │
                  │ (users.messages.send)│
                  └──────────┬───────────┘
                             │
            ┌────────────────┴────────────────┐
            ▼                                 ▼
┌───────────────────────────┐   ┌───────────────────────────┐
│ College 1 (COEP Demo)     │   │ College 2 (VJTI Demo)     │
│ coep.demo@gmail.com       │   │ vjti.demo@gmail.com       │
└───────────────────────────┘   └───────────────────────────┘
```

### Core Security & Reliability Guarantees:
1. **Zero Gmail Passwords**: FDRPravah never requests, stores, or handles Google account passwords. All authorizations use Google OAuth 2.0 access & refresh tokens.
2. **Minimal Privilege Scope**: Only `https://www.googleapis.com/auth/gmail.send` is requested. The application cannot read, delete, or modify any user emails.
3. **Safety Allowlist in Demo Mode**: When `DEMO_MODE=true`, the system strictly blocks email dispatch to any recipient not explicitly listed in `DEMO_EMAIL_ALLOWLIST`.
4. **Institutional Recipient Isolation**: Notifications are strictly scoped to the respective educational institution. College A will never receive College B's notifications.
5. **Accurate Delivery Telemetry**: The status `Accepted by Gmail` (`ACCEPTED_BY_GMAIL`) indicates Google's message intake acceptance, avoiding false claims of inbox receipt before mail transport.

---

## 2. Google Cloud Platform (GCP) Configuration

Follow these steps once to configure the administrator's Google Cloud project.

### Step 2.1: Create or Select a GCP Project
1. Log in to [Google Cloud Console](https://console.cloud.google.com/).
2. In the top project selector, click **New Project**.
3. Name the project `FDRPravah-SIH-2026` and click **Create**.

### Step 2.2: Enable the Gmail API
1. In the GCP Search Bar, search for **Gmail API**.
2. Click **Enable**.

### Step 2.3: Configure the OAuth Consent Screen
1. Navigate to **APIs & Services** > **OAuth consent screen** ([Direct Link](https://console.cloud.google.com/apis/credentials/consent)).
2. Select **External** (standard for non-Google Workspace accounts) and click **Create**.
3. Fill in required details:
   - **App name**: `FDRPravah Security Deposit Management`
   - **User support email**: Select your administrator Gmail account.
   - **Developer contact information**: Your email address.
4. Click **Save and Continue**.
5. On the **Scopes** page:
   - Click **Add or Remove Scopes**.
   - Filter and select: `https://www.googleapis.com/auth/gmail.send`.
   - Click **Update** and then **Save and Continue**.
6. On the **Test users** page (**CRITICAL**):
   - While the app is in *Testing* status, only registered test users can authorize it.
   - Click **+ ADD USERS**.
   - Add the administrator Gmail address (e.g., `admin.aicte@gmail.com`).
   - Add your recipient demo college Gmail addresses (e.g., `coep.demo@gmail.com`, `vjti.demo@gmail.com`).
   - Click **Save and Continue**.

> [!IMPORTANT]
> **Refresh Token Lifespan in Testing Mode:**
> Google Cloud OAuth apps in **Testing** publishing status issue refresh tokens valid for **7 days**. For an evaluation demo, this is sufficient. To keep tokens permanent indefinitely without 7-day expiration, click **Publish App** on the OAuth consent screen.

### Step 2.4: Create OAuth 2.0 Desktop Client Credentials
1. Navigate to **APIs & Services** > **Credentials** ([Direct Link](https://console.cloud.google.com/apis/credentials)).
2. Click **+ CREATE CREDENTIALS** > **OAuth client ID**.
3. In **Application type**, select **Desktop app**.
4. In **Name**, enter `FDRPravah Admin CLI`.
5. Click **Create**.
6. In the dialog that appears, click **DOWNLOAD JSON**.
7. Rename the downloaded file to:
   ```
   credentials/gmail_credentials.json
   ```
   *(Ensure this file is placed inside the `d:\FDR-Backend\credentials` folder or project root)*

---

## 3. Generate Authorized OAuth Token via CLI

Run the included authorization script to link the administrator Gmail account:

```powershell
# From project root (d:\FDR-Backend)
python scripts/authorize_gmail.py
```

### What happens:
1. The script loads `credentials/gmail_credentials.json`.
2. A browser window opens prompting you to sign in with your administrator Gmail account (`admin.aicte@gmail.com`).
3. Google displays a standard warning: *"Google hasn't verified this app"*. Click **Advanced** > **Go to FDRPravah (unsafe)**.
4. Review the requested permission: *"Send email on your behalf"*. Click **Continue**.
5. The script generates and saves the authorized token with offline refresh access to:
   ```
   credentials/gmail_token.json
   ```
6. The script immediately queries the Gmail API profile to verify the connection and displays:
   ```
   ========================================================================
     LIVE GMAIL API GATEWAY VERIFIED!
     Authorized Administrator Email: admin.aicte@gmail.com
     Total Messages in Mailbox   : 142
   ========================================================================
   ```

---

## 4. Environment Configuration (`.env`)

Add or update the following variables in your `backend/.env` file:

```env
# Notification Provider Selection
EMAIL_PROVIDER=gmail
EMAIL_MODE=real
DEMO_MODE=true

# Safety Allowlist for Demonstration (Only these emails can receive messages)
DEMO_EMAIL_ALLOWLIST=["admin.aicte@gmail.com","coep.demo@gmail.com","vjti.demo@gmail.com"]

# Gmail Sender Account (Must match the authorized account)
GMAIL_SENDER_EMAIL=admin.aicte@gmail.com
GMAIL_TOKEN_PATH=credentials/gmail_token.json
GMAIL_CREDENTIALS_PATH=credentials/gmail_credentials.json
```

---

## 5. College Recipient Contact Registration

In FDRPravah, each educational institution has dedicated notification contacts.
Ensure your demo colleges have their real Gmail addresses registered:

### Demo Institution 1: College of Engineering Pune (COEP)
- **Institution Code**: `COEP-ENG-01`
- **Institution Name**: `COEP Technological University, Pune`
- **Accounts Officer Email**: `coep.demo@gmail.com`
- **Principal Email**: `coep.demo@gmail.com`
- **Email Notifications**: Enabled

### Demo Institution 2: Veermata Jijabai Technological Institute (VJTI)
- **Institution Code**: `VJTI-ENG-02`
- **Institution Name**: `Veermata Jijabai Technological Institute, Mumbai`
- **Accounts Officer Email**: `vjti.demo@gmail.com`
- **Principal Email**: `vjti.demo@gmail.com`
- **Email Notifications**: Enabled

You can configure these directly in the UI under **Notifications > Demo College Contacts** or via API `PATCH /api/v1/institutions/{id}`.

---

## 6. Live Demonstration Walkthrough for Evaluators

### Step 1: Verify Connection Health
1. Open the FDRPravah portal and navigate to **Governance & Rules > Notifications**.
2. Observe the **Google Gmail API Integration** card at the top:
   - **Status Badge**: `AUTHENTICATED (LIVE)`
   - **Administrator Sender Account**: `admin.aicte@gmail.com`
   - **Mode**: Real Delivery (`OAuth 2.0`)
   - **Allowlist Safety Filter**: Active with 3 demo addresses.

### Step 2: Trigger a Real Demonstration Dispatch
1. Click **Send Test Demonstration Email**.
2. Select:
   - **Target Institution**: *COEP Technological University*
   - **Target Contact**: *Accounts Officer (`coep.demo@gmail.com`)*
   - **Template**: *AICTE Official Manual Test Notice* or *30-Day Maturity Compliance Reminder*
   - **Custom Note**: `SIH 2026 Jury Live Demonstration Test`
3. Click **Dispatch Real Email**.

### Step 3: Inspect Delivery Telemetry
1. The modal confirms dispatch with status:
   `Accepted by Gmail (Message ID: 18f...ab3)`
2. The notification table immediately displays the newly created record with:
   - **Recipient**: `coep.demo@gmail.com`
   - **Sender**: `admin.aicte@gmail.com`
   - **Status**: `Accepted by Gmail`
   - **Provider**: `GoogleGmailApiEmailProvider`

### Step 4: Verify in Real Gmail Inbox
1. Open a browser window with the recipient Gmail account (`coep.demo@gmail.com`).
2. Refresh the inbox.
3. Observe the newly arrived email:
   - **From**: `FDRPravah | AICTE Security Deposit Management <admin.aicte@gmail.com>`
   - **Subject**: `[AICTE Compliance Alert] FDR Maturity Approaching — 30 Days Reminder`
   - **Styling**: AICTE Government header, institutional branding, clean HTML table, masked FDR numbers (`***2522`), and clear call to action.

---

## 7. Troubleshooting & FAQ

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| `GMAIL_TOKEN_MISSING` | `credentials/gmail_token.json` does not exist | Run `python scripts/authorize_gmail.py` to authenticate. |
| `DEMO_ALLOWLIST_BLOCKED` | Recipient email not in `DEMO_EMAIL_ALLOWLIST` | Add the email to `DEMO_EMAIL_ALLOWLIST` in `.env` and restart backend. |
| `Token has been expired or revoked` | 7 days passed in Testing mode | Re-run `python scripts/authorize_gmail.py` or publish the app in GCP OAuth consent screen. |
| `Access blocked: Test user required` | The email you are logging in with was not added as a Test User | In GCP Console > OAuth consent screen > Test users, add the email address. |
| `HttpError 403: Insufficient Permission` | Token was generated without `gmail.send` scope | Delete `credentials/gmail_token.json` and re-run `python scripts/authorize_gmail.py`. |
| Reverting to mock mode | Offline or testing without Google Cloud | Set `EMAIL_MODE=simulated` and `EMAIL_PROVIDER=mock` in `.env`. |

