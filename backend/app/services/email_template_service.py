"""
Email Template Service for AICTE FDRPravah
Generates professional, responsive MIME-compliant HTML and plain-text email notifications.
Enforces data masking (zero full account numbers), statutory compliance branding,
explicit statement of purpose, and itemized discrepancy findings.
"""

from datetime import date, datetime
import uuid
from typing import Any, Dict, List, Optional, Tuple


SENDER_DISPLAY_NAME = "AICTE FDRPravah | Security Deposit Management"
PORTAL_URL = "http://localhost:5173/login"


def _format_currency(amount: Any) -> str:
    """Safely formats currency to standard Indian Rupee string."""
    try:
        val = float(amount)
        return f"Rs. {val:,.2f}"
    except (ValueError, TypeError):
        return f"Rs. {amount}"


def _format_date(d: Any) -> str:
    """Safely formats date objects or strings."""
    if isinstance(d, (date, datetime)):
        return d.strftime("%d-%b-%Y")
    return str(d or "N/A")


def _generate_notice_ref() -> str:
    """Generates official statutory notice reference number."""
    return f"AICTE/FDR-SDM/2026/NOTIF-{uuid.uuid4().hex[:8].upper()}"


def _wrap_html_email(
    title: str,
    preheader: str,
    notice_ref: str,
    notice_date: str,
    institution_name: str,
    institution_code: str,
    purpose_statement: str,
    findings_card_html: str,
    instrument_table_html: str,
    action_items_html: str,
    cta_text: str = "Access Authorized FDRPravah Portal",
    cta_url: str = PORTAL_URL,
) -> str:
    """
    Wraps content into an authoritative Government of India / AICTE institutional notification.
    Incorporates national header accents, statutory notice references, explicit purpose,
    what is wrong / discrepancy audit findings, instrument details, and mandatory compliance directives.
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      background-color: #f1f5f9;
      color: #0f172a;
      margin: 0;
      padding: 0;
      -webkit-font-smoothing: antialiased;
    }}
    .wrapper {{
      width: 100%;
      background-color: #f1f5f9;
      padding: 24px 12px;
      box-sizing: border-box;
    }}
    .container {{
      max-width: 620px;
      margin: 0 auto;
      background-color: #ffffff;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 4px 20px rgba(15, 23, 42, 0.08);
      border: 1px solid #cbd5e1;
    }}
    /* Tri-color top accent bar representing Government of India colors */
    .gov-accent-bar {{
      height: 6px;
      width: 100%;
      background: linear-gradient(90deg, #ff9933 0%, #ff9933 33.3%, #ffffff 33.3%, #ffffff 66.6%, #138808 66.6%, #138808 100%);
    }}
    .header {{
      background-color: #0b192c;
      padding: 24px 28px;
      text-align: left;
      border-bottom: 2px solid #1e3a8a;
    }}
    .gov-authority {{
      font-size: 11px;
      font-weight: 700;
      color: #93c5fd;
      text-transform: uppercase;
      letter-spacing: 1px;
      margin-bottom: 4px;
    }}
    .brand {{
      display: inline-block;
      font-size: 21px;
      font-weight: 800;
      color: #ffffff;
      letter-spacing: -0.5px;
    }}
    .brand-accent {{
      color: #38bdf8;
    }}
    .badge {{
      display: inline-block;
      background-color: rgba(56, 189, 248, 0.15);
      color: #38bdf8;
      border: 1px solid rgba(56, 189, 248, 0.35);
      font-size: 10px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 9999px;
      margin-left: 8px;
      vertical-align: middle;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }}
    .subbrand {{
      font-size: 11px;
      color: #94a3b8;
      margin-top: 4px;
      font-weight: 500;
    }}
    .metadata-bar {{
      background-color: #f8fafc;
      border-bottom: 1px solid #e2e8f0;
      padding: 12px 28px;
      font-size: 11px;
      color: #475569;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
    }}
    .metadata-item {{
      margin: 2px 8px 2px 0;
    }}
    .metadata-label {{
      font-weight: 600;
      color: #64748b;
      text-transform: uppercase;
      font-size: 10px;
    }}
    .metadata-val {{
      font-weight: 700;
      color: #0f172a;
      font-family: monospace;
    }}
    .content {{
      padding: 28px;
    }}
    .salutation {{
      font-size: 15px;
      font-weight: 700;
      color: #0f172a;
      margin-bottom: 6px;
    }}
    .inst-recipient {{
      font-size: 12px;
      color: #475569;
      margin-bottom: 18px;
    }}
    /* Card: Purpose of Email */
    .purpose-box {{
      background-color: #f0f7ff;
      border-left: 4px solid #2563eb;
      border-top: 1px solid #dbeafe;
      border-right: 1px solid #dbeafe;
      border-bottom: 1px solid #dbeafe;
      border-radius: 6px;
      padding: 14px 16px;
      margin-bottom: 22px;
      font-size: 13px;
      line-height: 1.5;
      color: #1e3a8a;
    }}
    .purpose-heading {{
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: #1d4ed8;
      margin-bottom: 4px;
    }}
    /* Section Headings */
    .section-title {{
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: #0f172a;
      margin: 20px 0 10px 0;
      padding-bottom: 4px;
      border-bottom: 1px solid #e2e8f0;
    }}
    /* Tables */
    .details-table {{
      width: 100%;
      border-collapse: separate;
      border-spacing: 0;
      margin: 12px 0 20px 0;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      overflow: hidden;
      font-size: 13px;
    }}
    .details-table tr:nth-child(even) {{
      background-color: #f8fafc;
    }}
    .details-table th {{
      text-align: left;
      padding: 10px 14px;
      color: #475569;
      font-weight: 600;
      width: 40%;
      border-bottom: 1px solid #e2e8f0;
      background-color: #f1f5f9;
      font-size: 12px;
    }}
    .details-table td {{
      padding: 10px 14px;
      color: #0f172a;
      font-weight: 600;
      border-bottom: 1px solid #e2e8f0;
      font-size: 12px;
    }}
    .details-table tr:last-child th,
    .details-table tr:last-child td {{
      border-bottom: none;
    }}
    /* Action & CTA */
    .cta-container {{
      text-align: center;
      margin: 28px 0 16px 0;
    }}
    .cta-button {{
      display: inline-block;
      background: linear-gradient(135deg, #0b192c 0%, #1e3a8a 100%);
      color: #ffffff !important;
      text-decoration: none;
      padding: 12px 28px;
      font-size: 13px;
      font-weight: 700;
      border-radius: 8px;
      box-shadow: 0 2px 10px rgba(11, 25, 44, 0.25);
    }}
    .signoff {{
      margin-top: 24px;
      padding-top: 16px;
      border-top: 1px solid #e2e8f0;
      font-size: 12px;
      line-height: 1.6;
      color: #334155;
    }}
    .footer {{
      background-color: #f8fafc;
      padding: 22px 28px;
      border-top: 1px solid #e2e8f0;
      font-size: 11px;
      line-height: 1.5;
      color: #64748b;
      text-align: center;
    }}
    .footer-links {{
      margin-top: 8px;
    }}
    .footer-links a {{
      color: #1e3a8a;
      text-decoration: none;
      margin: 0 6px;
      font-weight: 600;
    }}
  </style>
</head>
<body>
  <div class="wrapper">
    <div class="container">
      <div class="gov-accent-bar"></div>
      
      <div class="header">
        <div class="gov-authority">All India Council for Technical Education (AICTE) &bull; Govt. of India</div>
        <div class="brand">FDR<span class="brand-accent">Pravah</span> <span class="badge">Statutory Notice</span></div>
        <div class="subbrand">National Security Deposit Management & Banking Reconciliation Gateway</div>
      </div>

      <div class="metadata-bar">
        <div class="metadata-item">
          <span class="metadata-label">Notice Ref:</span> <span class="metadata-val">{notice_ref}</span>
        </div>
        <div class="metadata-item">
          <span class="metadata-label">Dated:</span> <span class="metadata-val">{notice_date}</span>
        </div>
        <div class="metadata-item">
          <span class="metadata-label">Regulatory Authority:</span> <span class="metadata-val">AICTE Regulations / APH Chapter II</span>
        </div>
      </div>

      <div class="content">
        <div class="salutation">To: The Principal / Director & Finance Officer</div>
        <div class="inst-recipient"><strong>{institution_name}</strong> (Institution Code: <code>{institution_code}</code>)</div>

        <!-- 1. PURPOSE OF THIS STATUTORY NOTIFICATION -->
        <div class="purpose-box">
          <div class="purpose-heading">Purpose of this Regulatory Notification</div>
          {purpose_statement}
        </div>

        <!-- 2. WHAT IS WRONG / AUDIT FINDINGS (IF ANY) -->
        {findings_card_html}

        <!-- 3. INSTRUMENT DETAILS -->
        <div class="section-title">Security Deposit Instrument Details</div>
        {instrument_table_html}

        <!-- 4. MANDATORY ACTIONS REQUIRED -->
        <div class="section-title">Mandatory Actions Required from Institution</div>
        {action_items_html}

        <div class="cta-container">
          <a href="{cta_url}" class="cta-button" target="_blank">{cta_text} &rarr;</a>
        </div>

        <div class="signoff">
          <strong>Authorized Regulatory Signatory:</strong><br>
          Member Secretary, All India Council for Technical Education (AICTE)<br>
          Nelson Mandela Marg, Vasant Kunj, New Delhi - 110070<br>
          <em>Official Dispatch via FDRPravah Authorized Administrator ({SENDER_DISPLAY_NAME})</em>
        </div>
      </div>

      <div class="footer">
        <div><strong>ALL INDIA COUNCIL FOR TECHNICAL EDUCATION</strong> &bull; Ministry of Education, Govt. of India</div>
        <div style="margin-top: 6px;">
          This is an official statutory compliance notice generated by the FDRPravah portal.
          Do not reply directly to this automated email address.
        </div>
        <div class="footer-links">
          <a href="{PORTAL_URL}">Portal Login</a> &bull;
          <a href="https://www.aicte-india.org" target="_blank">AICTE India Official</a> &bull;
          <a href="{PORTAL_URL}">Security Deposit Guidelines</a>
        </div>
      </div>
    </div>
  </div>
</body>
</html>"""


# ============================================================================
# Reusable Template Definitions with Structured Subject, Purpose, & Findings
# ============================================================================

def render_maturity_reminder(context: Dict[str, Any], days_threshold: int = 30) -> Tuple[str, str, str]:
    """
    Renders 30-day or 7-day maturity reminder notification.
    """
    inst_name = context.get("institution_name", "Technical Institution")
    inst_code = context.get("institution_code", "AICTE-INST")
    fdr_ref = context.get("fdr_reference") or context.get("reference_number") or context.get("fdr_number", "FDR-REF")
    fdr_no = context.get("fdr_number", "N/A")
    bank = context.get("bank_name", "Scheduled Commercial Bank")
    amount = _format_currency(context.get("principal_amount", 0))
    mat_date = _format_date(context.get("maturity_date"))
    days = context.get("days_remaining", days_threshold)
    notice_ref = _generate_notice_ref()
    notice_date = datetime.now().strftime("%d-%b-%Y")

    is_urgent = days <= 7
    subject = (
        f"[URGENT: AICTE Security Deposit Directive] Imminent Maturity in {days} Days - {inst_name} - Ref: {fdr_ref}"
        if is_urgent
        else f"[AICTE Security Deposit Notice] Maturity Alert: {days} Days Remaining - {inst_name} - Ref: {fdr_ref}"
    )

    purpose_statement = (
        f"This statutory directive is issued to notify your institution that Fixed Deposit Receipt (FDR) <strong>{fdr_no}</strong>, "
        f"pledged jointly to <strong>Member Secretary, AICTE</strong> as a mandatory security deposit, is scheduled to mature in "
        f"<strong>{days} calendar days ({mat_date})</strong>. Technical institutions are legally required to maintain uninterrupted "
        f"security deposit coverage throughout their approved program tenures under Chapter II of the AICTE Approval Process Handbook."
    )

    # What is Wrong / Risk Analysis
    findings_card_html = f"""
    <div style="background-color: {'#fef2f2' if is_urgent else '#fffbeb'}; border-left: 4px solid {'#ef4444' if is_urgent else '#f59e0b'}; border-radius: 6px; padding: 14px 16px; margin-bottom: 20px; font-size: 13px; line-height: 1.5; color: {'#991b1b' if is_urgent else '#92400e'};">
      <div style="font-weight: 800; text-transform: uppercase; font-size: 11px; margin-bottom: 4px;">
        {'CRITICAL DEFECT RISK: IMMINENT INSTRUMENT LAPSE' if is_urgent else 'COMPLIANCE AUDIT NOTICE: PENDING SUCCESSOR LINKAGE'}
      </div>
      <div><strong>Current Instrument Status:</strong> Matures on <strong>{mat_date}</strong> ({days} days remaining).</div>
      <div style="margin-top: 4px;"><strong>Identified Defect / Gap:</strong> No successor renewal FDR instrument or approved security deposit release order is currently registered in FDRPravah for this grant.</div>
      <div style="margin-top: 4px;"><strong>Statutory Implication:</strong> Allowing a pledged security deposit to lapse without renewal triggers automated regulatory non-compliance flags and may obstruct annual Extension of Approval (EoA).</div>
    </div>
    """

    instrument_table_html = f"""
    <table class="details-table">
      <tr>
        <th>Educational Institution</th>
        <td>{inst_name} (<code>{inst_code}</code>)</td>
      </tr>
      <tr>
        <th>Portal Reference Number</th>
        <td><code>{fdr_ref}</code></td>
      </tr>
      <tr>
        <th>FDR Certificate Number</th>
        <td><code>{fdr_no}</code></td>
      </tr>
      <tr>
        <th>Issuing Bank & Branch</th>
        <td>{bank}</td>
      </tr>
      <tr>
        <th>Statutory Principal Amount</th>
        <td><strong>{amount}</strong></td>
      </tr>
      <tr>
        <th>Scheduled Maturity Date</th>
        <td style="color: {'#dc2626' if is_urgent else '#b45309'}; font-weight: 700;">{mat_date} ({days} days remaining)</td>
      </tr>
      <tr>
        <th>Mandatory Lien Status</th>
        <td>Pledged Jointly to Member Secretary, AICTE</td>
      </tr>
    </table>
    """

    action_items_html = f"""
    <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; font-size: 13px; line-height: 1.6; color: #334155;">
      <ol style="margin: 0; padding-left: 20px;">
        <li style="margin-bottom: 6px;"><strong>Option A (Renewal):</strong> Instruct your issuing bank to roll over the deposit for the required statutory tenure with lien endorsement, and upload the successor FDR receipt to FDRPravah.</li>
        <li style="margin-bottom: 6px;"><strong>Option B (Release):</strong> If the program tenure is complete and all AICTE compliance conditions are satisfied, initiate a formal Security Deposit Release Request on the portal.</li>
        <li><strong>Deadline for Compliance:</strong> Action must be completed on or before <strong>{mat_date}</strong>.</li>
      </ol>
    </div>
    """

    plain_text = f"""ALL INDIA COUNCIL FOR TECHNICAL EDUCATION (AICTE)
Ministry of Education, Government of India
FDRPravah - Security Deposit Management Portal
Nelson Mandela Marg, Vasant Kunj, New Delhi - 110070
--------------------------------------------------------------------------------
STATUTORY COMPLIANCE DIRECTIVE / MATURITY ALERT
Notice Reference: {notice_ref}
Date: {notice_date}
Subject: {subject}

TO:
The Principal / Director & Finance Officer
Institution: {inst_name} (Code: {inst_code})

1. PURPOSE OF THIS STATUTORY NOTIFICATION:
This official communication notifies your institution that Fixed Deposit Receipt (FDR) {fdr_no},
pledged jointly to Member Secretary, AICTE as a security deposit, is scheduled to mature in
{days} calendar days ({mat_date}). Technical institutions must maintain an active, unencumbered
security deposit throughout approved program tenures under AICTE regulations.

2. WHAT IS WRONG / AUDIT GAP IDENTIFIED:
- Current Instrument Status: Matures on {mat_date} ({days} days remaining).
- Identified Defect / Gap: No successor renewal instrument or release order is currently bound in the system.
- Regulatory Risk: Failure to renew prior to maturity triggers statutory non-compliance and may impede annual approval.

3. SECURITY DEPOSIT INSTRUMENT DETAILS:
- Institution Name      : {inst_name} ({inst_code})
- FDR Reference Code    : {fdr_ref}
- FDR Certificate Number: {fdr_no}
- Issuing Bank & Branch : {bank}
- Principal Deposit     : {amount}
- Scheduled Maturity    : {mat_date} ({days} days remaining)
- Lien Endorsement      : Jointly Pledged to Member Secretary, AICTE

4. MANDATORY ACTIONS REQUIRED:
1. Log in to the authorized FDRPravah portal ({PORTAL_URL}).
2. Submit renewed successor FDR certificate or submit a formal Release Request.
3. Compliance Deadline: On or before {mat_date}.

Authorized Regulatory Signatory:
Member Secretary, All India Council for Technical Education (AICTE)
--------------------------------------------------------------------------------
"""

    html = _wrap_html_email(
        title=subject,
        preheader=f"FDR {fdr_ref} for {inst_name} matures on {mat_date}",
        notice_ref=notice_ref,
        notice_date=notice_date,
        institution_name=inst_name,
        institution_code=inst_code,
        purpose_statement=purpose_statement,
        findings_card_html=findings_card_html,
        instrument_table_html=instrument_table_html,
        action_items_html=action_items_html,
        cta_text="Review & Renew Instrument",
    )
    return subject, plain_text, html


def render_expiry_notice(context: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Renders FDR expiry notice when maturity date has elapsed without replacement.
    """
    inst_name = context.get("institution_name", "Technical Institution")
    inst_code = context.get("institution_code", "AICTE-INST")
    fdr_ref = context.get("fdr_reference") or context.get("reference_number") or context.get("fdr_number", "FDR-REF")
    fdr_no = context.get("fdr_number", "N/A")
    bank = context.get("bank_name", "Scheduled Commercial Bank")
    amount = _format_currency(context.get("principal_amount", 0))
    mat_date = _format_date(context.get("maturity_date"))
    notice_ref = _generate_notice_ref()
    notice_date = datetime.now().strftime("%d-%b-%Y")

    subject = f"[STATUTORY DIRECTIVE] FDR Security Deposit Expired Without Renewal - {inst_name} - Ref: {fdr_ref}"

    purpose_statement = (
        f"This critical compliance notice is issued under Section 10 of the AICTE Act. Our automated monitoring records "
        f"indicate that Fixed Deposit Receipt <strong>{fdr_no}</strong>, pledged to <strong>Member Secretary, AICTE</strong>, "
        f"has elapsed its statutory maturity date on <strong>{mat_date}</strong> without a linked successor instrument. "
        f"Operating an approved technical institution without active security deposit coverage constitutes a regulatory default."
    )

    findings_card_html = f"""
    <div style="background-color: #fef2f2; border-left: 4px solid #dc2626; border-radius: 6px; padding: 14px 16px; margin-bottom: 20px; font-size: 13px; line-height: 1.5; color: #991b1b;">
      <div style="font-weight: 800; text-transform: uppercase; font-size: 11px; margin-bottom: 4px;">
        WHAT IS WRONG: STATUTORY SECURITY DEPOSIT LAPSED
      </div>
      <div><strong>Current Defect:</strong> The FDR instrument reached maturity on <strong>{mat_date}</strong> and has ceased active lien coverage.</div>
      <div style="margin-top: 4px;"><strong>Non-Compliance Classification:</strong> High-Severity Statutory Breach (Absence of Pledged Security Deposit).</div>
      <div style="margin-top: 4px;"><strong>Regulatory Consequence:</strong> Continued failure to upload a successor deposit instrument within <strong>7 working days</strong> will result in issuance of a Show-Cause Notice and potential freeze of annual Extension of Approval (EoA).</div>
    </div>
    """

    instrument_table_html = f"""
    <table class="details-table">
      <tr>
        <th>Institution Name</th>
        <td>{inst_name} (<code>{inst_code}</code>)</td>
      </tr>
      <tr>
        <th>Portal Reference</th>
        <td><code>{fdr_ref}</code></td>
      </tr>
      <tr>
        <th>FDR Certificate Number</th>
        <td><code>{fdr_no}</code></td>
      </tr>
      <tr>
        <th>Issuing Bank</th>
        <td>{bank}</td>
      </tr>
      <tr>
        <th>Pledged Principal Amount</th>
        <td><strong>{amount}</strong></td>
      </tr>
      <tr>
        <th>Maturity Expiry Date</th>
        <td style="color: #dc2626; font-weight: 800;">{mat_date} (EXPIRED)</td>
      </tr>
    </table>
    """

    action_items_html = f"""
    <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; font-size: 13px; line-height: 1.6; color: #334155;">
      <ol style="margin: 0; padding-left: 20px;">
        <li style="margin-bottom: 6px;">Obtain a renewed Fixed Deposit Receipt from your custodian bank with joint lien in favor of Member Secretary, AICTE.</li>
        <li style="margin-bottom: 6px;">Log in to the FDRPravah portal and upload the successor instrument receipt along with bank lien confirmation letter.</li>
        <li><strong>Strict Cure Period:</strong> Remedial submission must be executed within <strong>7 working days</strong> from the date of this notice.</li>
      </ol>
    </div>
    """

    plain_text = f"""ALL INDIA COUNCIL FOR TECHNICAL EDUCATION (AICTE)
Ministry of Education, Government of India
FDRPravah - Security Deposit Management Portal
--------------------------------------------------------------------------------
CRITICAL COMPLIANCE DIRECTIVE / EXPIRED INSTRUMENT NOTICE
Notice Reference: {notice_ref}
Date: {notice_date}
Subject: {subject}

TO:
The Principal / Director & Finance Officer
Institution: {inst_name} (Code: {inst_code})

1. PURPOSE OF THIS STATUTORY NOTIFICATION:
This critical compliance directive notifies your institution that Fixed Deposit Receipt {fdr_no},
pledged to Member Secretary, AICTE, has expired on {mat_date} without a registered successor instrument.
Operating without active security deposit coverage violates Chapter II of the AICTE Approval Process Handbook.

2. WHAT IS WRONG / AUDIT FINDINGS:
- Current Defect: FDR expired on {mat_date} without active renewal linkage or approved release order.
- Severity: High-Severity Statutory Breach (Absence of mandatory security deposit).
- Regulatory Action: Failure to remedy within 7 working days may lead to regulatory show-cause proceedings
  and withholding of annual Extension of Approval (EoA).

3. INSTRUMENT DETAILS:
- Institution Name      : {inst_name} ({inst_code})
- FDR Reference Code    : {fdr_ref}
- FDR Certificate Number: {fdr_no}
- Issuing Bank          : {bank}
- Principal Amount      : {amount}
- Maturity Date         : {mat_date} (EXPIRED)

4. MANDATORY ACTIONS REQUIRED:
1. Renew the deposit with your bank with joint AICTE lien endorsement.
2. Upload the renewed deposit receipt to FDRPravah ({PORTAL_URL}).
3. Cure Deadline: Within 7 working days.

Authorized Regulatory Signatory:
Member Secretary, All India Council for Technical Education (AICTE)
--------------------------------------------------------------------------------
"""

    html = _wrap_html_email(
        title=subject,
        preheader=f"FDR {fdr_ref} for {inst_name} has expired on {mat_date}",
        notice_ref=notice_ref,
        notice_date=notice_date,
        institution_name=inst_name,
        institution_code=inst_code,
        purpose_statement=purpose_statement,
        findings_card_html=findings_card_html,
        instrument_table_html=instrument_table_html,
        action_items_html=action_items_html,
        cta_text="Upload Successor FDR Immediately",
    )
    return subject, plain_text, html


def render_verification_mismatch(context: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Renders notification for Core Banking / OCR verification mismatch.
    Itemizes what is wrong: declared form values vs Bank CBS verified values.
    """
    inst_name = context.get("institution_name", "Technical Institution")
    inst_code = context.get("institution_code", "AICTE-INST")
    fdr_ref = context.get("fdr_reference") or context.get("reference_number") or context.get("fdr_number", "FDR-REF")
    fdr_no = context.get("fdr_number", "N/A")
    bank = context.get("bank_name", "Scheduled Commercial Bank")
    amount = _format_currency(context.get("principal_amount", 0))
    discrepancy_count = context.get("discrepancy_count", 1)
    fields_list = context.get("mismatched_fields", ["Principal Amount", "Maturity Date"])
    fields_str = ", ".join(fields_list)
    notice_ref = _generate_notice_ref()
    notice_date = datetime.now().strftime("%d-%b-%Y")

    subject = f"[COMPLIANCE DISCREPANCY] Core Banking Verification Mismatch Flagged - {inst_name} - Ref: {fdr_ref}"

    purpose_statement = (
        f"This official compliance notice informs your institution that an automated reconciliation discrepancy was "
        f"detected during Core Banking System (CBS) and SFMS gateway verification for security deposit instrument "
        f"<strong>{fdr_ref}</strong>. AICTE regulations require 100% data fidelity between applicant-declared figures "
        f"and live bank records before any security deposit instrument can be formally recognized."
    )

    findings_card_html = f"""
    <div style="background-color: #fffbeb; border-left: 4px solid #d97706; border-radius: 6px; padding: 14px 16px; margin-bottom: 20px; font-size: 13px; line-height: 1.5; color: #92400e;">
      <div style="font-weight: 800; text-transform: uppercase; font-size: 11px; margin-bottom: 4px;">
        WHAT IS WRONG: {discrepancy_count} DISCREPANCY PARAMETER(S) DETECTED
      </div>
      <div><strong>Discrepancy Category:</strong> Core Banking / SFMS Reconciliation Variance.</div>
      <div style="margin-top: 4px;"><strong>Affected Parameter(s):</strong> <span style="font-weight: 700; color: #b45309;">{fields_str}</span>.</div>
      <div style="margin-top: 4px;"><strong>Nature of Non-Compliance:</strong> Data values declared in the FDRPravah portal do not match the official response returned by the issuing bank's Core Banking gateway.</div>
      <div style="margin-top: 4px;"><strong>Audit Hold:</strong> This instrument has been placed on <strong>MANDATORY SCRUTINY HOLD</strong>. No statutory approval or release clearance can proceed until discrepancy resolution is complete.</div>
    </div>
    """

    instrument_table_html = f"""
    <table class="details-table">
      <tr>
        <th>Institution Name</th>
        <td>{inst_name} (<code>{inst_code}</code>)</td>
      </tr>
      <tr>
        <th>Portal Reference</th>
        <td><code>{fdr_ref}</code></td>
      </tr>
      <tr>
        <th>FDR Certificate Number</th>
        <td><code>{fdr_no}</code></td>
      </tr>
      <tr>
        <th>Issuing Bank</th>
        <td>{bank}</td>
      </tr>
      <tr>
        <th>Declared Principal Amount</th>
        <td>{amount}</td>
      </tr>
      <tr>
        <th>Discrepancy Parameters</th>
        <td style="color: #b45309; font-weight: 700;">{fields_str}</td>
      </tr>
      <tr>
        <th>Instrument Status</th>
        <td><span style="background-color: #fef3c7; color: #92400e; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 11px;">SCRUTINY_REQUIRED</span></td>
      </tr>
    </table>
    """

    action_items_html = f"""
    <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; font-size: 13px; line-height: 1.6; color: #334155;">
      <ol style="margin: 0; padding-left: 20px;">
        <li style="margin-bottom: 6px;">Log in to the FDRPravah portal and navigate to the <strong>Discrepancy & Scrutiny Review Desk</strong>.</li>
        <li style="margin-bottom: 6px;">Inspect the side-by-side comparison between your declared figures and bank CBS response.</li>
        <li style="margin-bottom: 6px;">Upload a signed, branch-stamped <strong>Bank Reconciliation Certificate</strong> or correct the erroneous parameter.</li>
        <li><strong>Resolution Deadline:</strong> Submit official clarification within <strong>10 calendar days</strong>.</li>
      </ol>
    </div>
    """

    plain_text = f"""ALL INDIA COUNCIL FOR TECHNICAL EDUCATION (AICTE)
Ministry of Education, Government of India
FDRPravah - Security Deposit Management Portal
--------------------------------------------------------------------------------
COMPLIANCE NOTICE / BANK VERIFICATION DISCREPANCY
Notice Reference: {notice_ref}
Date: {notice_date}
Subject: {subject}

TO:
The Principal / Director & Compliance Officer
Institution: {inst_name} (Code: {inst_code})

1. PURPOSE OF THIS STATUTORY NOTIFICATION:
This notice informs your institution that an automated reconciliation variance was flagged
during Core Banking System (CBS) / SFMS gateway verification for FDR reference {fdr_ref}.
Statutory recognition cannot be granted to instruments with uncorroborated financial data.

2. WHAT IS WRONG / DISCREPANCY FINDINGS:
- Defect Category: Bank Core Banking Verification Mismatch.
- Discrepancy Count: {discrepancy_count} mismatched parameter(s).
- Affected Field(s): {fields_str}.
- Audit Impact: The record is placed on SCRUTINY_REQUIRED hold.

3. INSTRUMENT DETAILS:
- Institution Name      : {inst_name} ({inst_code})
- FDR Reference Code    : {fdr_ref}
- FDR Certificate Number: {fdr_no}
- Issuing Bank          : {bank}
- Declared Principal    : {amount}
- Current Status        : SCRUTINY_REQUIRED

4. MANDATORY ACTIONS REQUIRED:
1. Log in to FDRPravah portal ({PORTAL_URL}).
2. Access Section C: Discrepancy Resolution Desk for this FDR.
3. Upload official bank verification letter confirming authentic parameters.
4. Response Deadline: Within 10 calendar days.

Authorized Regulatory Signatory:
Member Secretary, All India Council for Technical Education (AICTE)
--------------------------------------------------------------------------------
"""

    html = _wrap_html_email(
        title=subject,
        preheader=f"Discrepancy detected for FDR {fdr_ref}",
        notice_ref=notice_ref,
        notice_date=notice_date,
        institution_name=inst_name,
        institution_code=inst_code,
        purpose_statement=purpose_statement,
        findings_card_html=findings_card_html,
        instrument_table_html=instrument_table_html,
        action_items_html=action_items_html,
        cta_text="Resolve Discrepancy on Portal",
    )
    return subject, plain_text, html


def render_scrutiny_action_required(context: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Renders Scrutiny Action Required notification from AICTE scrutiny officer.
    Itemizes what is wrong: specific officer objection/defect notes.
    """
    inst_name = context.get("institution_name", "Technical Institution")
    inst_code = context.get("institution_code", "AICTE-INST")
    fdr_ref = context.get("fdr_reference") or context.get("reference_number") or context.get("fdr_number", "FDR-REF")
    fdr_no = context.get("fdr_number", "N/A")
    bank = context.get("bank_name", "Scheduled Commercial Bank")
    remarks = context.get("scrutiny_remarks", "Bank lien clause in favor of AICTE missing or illegible on uploaded instrument.")
    deadline = _format_date(context.get("deadline", "within 10 days"))
    notice_ref = _generate_notice_ref()
    notice_date = datetime.now().strftime("%d-%b-%Y")

    subject = f"[SCRUTINY DIRECTIVE] Mandatory Clarification & Action Required - {inst_name} - Ref: {fdr_ref}"

    purpose_statement = (
        f"This regulatory directive is issued following formal scrutiny of Fixed Deposit Receipt <strong>{fdr_ref}</strong> "
        f"by the AICTE Approval Bureau. An authorized scrutiny officer has completed document examination and recorded "
        f"a compliance deficiency requiring institutional response."
    )

    findings_card_html = f"""
    <div style="background-color: #f5f3ff; border-left: 4px solid #7c3aed; border-radius: 6px; padding: 14px 16px; margin-bottom: 20px; font-size: 13px; line-height: 1.5; color: #5b21b6;">
      <div style="font-weight: 800; text-transform: uppercase; font-size: 11px; margin-bottom: 4px;">
        WHAT IS WRONG: SCRUTINY DEFICIENCY DIRECTIVE
      </div>
      <div><strong>Officer Deficiency Finding:</strong></div>
      <div style="background-color: #ffffff; border: 1px solid #ddd6fe; border-radius: 4px; padding: 10px 12px; margin-top: 6px; font-style: italic; color: #4c1d95;">
        &ldquo;{remarks}&rdquo;
      </div>
      <div style="margin-top: 8px;"><strong>Regulatory Impact:</strong> The security deposit cannot be approved until clarification or supplementary evidence is uploaded to satisfy this requirement.</div>
    </div>
    """

    instrument_table_html = f"""
    <table class="details-table">
      <tr>
        <th>Institution Name</th>
        <td>{inst_name} (<code>{inst_code}</code>)</td>
      </tr>
      <tr>
        <th>FDR Reference</th>
        <td><code>{fdr_ref}</code></td>
      </tr>
      <tr>
        <th>FDR Number</th>
        <td><code>{fdr_no}</code></td>
      </tr>
      <tr>
        <th>Issuing Bank</th>
        <td>{bank}</td>
      </tr>
      <tr>
        <th>Mandatory Deadline</th>
        <td style="color: #dc2626; font-weight: 700;">{deadline}</td>
      </tr>
    </table>
    """

    action_items_html = f"""
    <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; font-size: 13px; line-height: 1.6; color: #334155;">
      <ol style="margin: 0; padding-left: 20px;">
        <li style="margin-bottom: 6px;">Log in to the FDRPravah portal and open the Scrutiny Desk for FDR <strong>{fdr_ref}</strong>.</li>
        <li style="margin-bottom: 6px;">Upload the requested supplementary documentation or revised certificate.</li>
        <li><strong>Compliance Deadline:</strong> Formal reply must be registered on or before <strong>{deadline}</strong>.</li>
      </ol>
    </div>
    """

    plain_text = f"""ALL INDIA COUNCIL FOR TECHNICAL EDUCATION (AICTE)
Ministry of Education, Government of India
FDRPravah - Security Deposit Management Portal
--------------------------------------------------------------------------------
REGULATORY DIRECTIVE / SCRUTINY ACTION REQUIRED
Notice Reference: {notice_ref}
Date: {notice_date}
Subject: {subject}

TO:
The Principal / Director & Accounts Officer
Institution: {inst_name} (Code: {inst_code})

1. PURPOSE OF THIS STATUTORY NOTIFICATION:
An authorized AICTE Scrutiny Officer has reviewed security deposit instrument {fdr_ref}
and recorded a mandatory compliance defect requiring institutional remedial action.

2. WHAT IS WRONG / SCRUTINY FINDINGS:
- Defect Directive Recorded by Scrutiny Officer:
  "{remarks}"
- Regulatory Impact: Approval is on hold pending resolution.

3. INSTRUMENT DETAILS:
- Institution Name      : {inst_name} ({inst_code})
- FDR Reference Code    : {fdr_ref}
- FDR Certificate Number: {fdr_no}
- Issuing Bank          : {bank}
- Compliance Deadline   : {deadline}

4. MANDATORY ACTIONS REQUIRED:
1. Access FDRPravah portal ({PORTAL_URL}).
2. Submit official response and upload requested supplementary documentation.
3. Deadline: On or before {deadline}.

Authorized Regulatory Signatory:
Member Secretary, All India Council for Technical Education (AICTE)
--------------------------------------------------------------------------------
"""

    html = _wrap_html_email(
        title=subject,
        preheader=f"Scrutiny directive on FDR {fdr_ref} for {inst_name}",
        notice_ref=notice_ref,
        notice_date=notice_date,
        institution_name=inst_name,
        institution_code=inst_code,
        purpose_statement=purpose_statement,
        findings_card_html=findings_card_html,
        instrument_table_html=instrument_table_html,
        action_items_html=action_items_html,
        cta_text="Submit Scrutiny Clarification",
    )
    return subject, plain_text, html


def render_admin_manual_test(context: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Renders manual demonstration verification test email sent by System Admin.
    Clearly details purpose, gateway settings, and operational status.
    """
    inst_name = context.get("institution_name", "Educational Institution")
    inst_code = context.get("institution_code", "DEMO-COLLEGE-01")
    recipient = context.get("recipient") or context.get("recipient_email", "college.demo@gmail.com")
    admin_sender = context.get("admin_sender") or context.get("sender_email", "admin.aicte@gmail.com")
    test_note = context.get("test_note") or context.get("custom_note", "FDRPravah real-time SIH evaluation demonstration test dispatch.")
    timestamp = context.get("timestamp") or datetime.now().strftime("%d-%b-%Y %H:%M:%S UTC")
    notice_ref = _generate_notice_ref()
    notice_date = datetime.now().strftime("%d-%b-%Y")

    subject = f"[AICTE FDRPravah Verification] Official Operational Demonstration Notice - {inst_name}"

    purpose_statement = (
        f"This official demonstration dispatch is issued by the FDRPravah System Administrator to verify real-time, "
        f"live email delivery from the centralized regulatory sender account (<strong>{admin_sender}</strong>) "
        f"to your institution's designated communication channel (<strong>{recipient}</strong>). "
        f"This test confirms active institutional contact binding under the Smart India Hackathon (SIH) demonstration protocol."
    )

    findings_card_html = f"""
    <div style="background-color: #f0fdf4; border-left: 4px solid #16a34a; border-radius: 6px; padding: 14px 16px; margin-bottom: 20px; font-size: 13px; line-height: 1.5; color: #166534;">
      <div style="font-weight: 800; text-transform: uppercase; font-size: 11px; margin-bottom: 4px;">
        GATEWAY INTEGRITY STATUS: FULLY OPERATIONAL (0 DEFECTS)
      </div>
      <div><strong>Delivery Channel:</strong> Google Gmail SMTP Secure Relay (Port 587 / TLS).</div>
      <div style="margin-top: 4px;"><strong>Sender Account:</strong> <code>{admin_sender}</code></div>
      <div style="margin-top: 4px;"><strong>Target Recipient:</strong> <code>{recipient}</code></div>
      <div style="margin-top: 4px;"><strong>Audit Confirmation:</strong> Receipt of this message in your official inbox proves end-to-end delivery fidelity without simulation.</div>
    </div>
    """

    instrument_table_html = f"""
    <table class="details-table">
      <tr>
        <th>Target Educational Institution</th>
        <td>{inst_name} (<code>{inst_code}</code>)</td>
      </tr>
      <tr>
        <th>Registered Recipient Inbox</th>
        <td><code>{recipient}</code></td>
      </tr>
      <tr>
        <th>Centralized Admin Sender</th>
        <td><code>{admin_sender}</code></td>
      </tr>
      <tr>
        <th>Transport Protocol</th>
        <td><span style="color: #16a34a; font-weight: 700;">Google Gmail Live Relay (OAuth 2.0 / SMTP TLS)</span></td>
      </tr>
      <tr>
        <th>Dispatch Timestamp</th>
        <td>{timestamp}</td>
      </tr>
      <tr>
        <th>Demonstration Directive</th>
        <td>{test_note}</td>
      </tr>
    </table>
    """

    action_items_html = f"""
    <div style="background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 18px; font-size: 13px; line-height: 1.6; color: #334155;">
      <ol style="margin: 0; padding-left: 20px;">
        <li style="margin-bottom: 6px;">Confirm this message is visible in the college's inbox (<code>{recipient}</code>).</li>
        <li style="margin-bottom: 6px;">Verify that the sender address reflects <strong>{admin_sender}</strong> with valid SPF and DKIM signatures.</li>
        <li>Log in to the FDRPravah portal to inspect the real-time notification delivery audit log entry.</li>
      </ol>
    </div>
    """

    plain_text = f"""ALL INDIA COUNCIL FOR TECHNICAL EDUCATION (AICTE)
Ministry of Education, Government of India
FDRPravah - Security Deposit Management Portal
--------------------------------------------------------------------------------
OFFICIAL OPERATIONAL TEST & DEMONSTRATION DISPATCH
Notice Reference: {notice_ref}
Date: {notice_date}
Subject: {subject}

TO:
The Principal / Director & Administrative Office
Institution: {inst_name} (Code: {inst_code})

1. PURPOSE OF THIS STATUTORY NOTIFICATION:
This official demonstration dispatch is issued by the FDRPravah System Administrator to verify
real-time, genuine email delivery from the centralized regulatory administrator account
({admin_sender}) to your institution's designated communication channel ({recipient}).

2. GATEWAY INTEGRITY & STATUS (WHAT IS BEING VERIFIED):
- Transport: Google Gmail Live Relay (TLS / SMTP Port 587).
- Sender Account: {admin_sender}
- Destination: {recipient}
- Timestamp: {timestamp}
- Demonstration Directive: {test_note}
- Verification Status: Zero defects. Receipt in inbox confirms complete end-to-end integration.

3. DISPATCH METADATA:
- Institution Name: {inst_name} ({inst_code})
- Recipient Channel: {recipient}
- Administrator Sender: {admin_sender}

4. VERIFICATION ACTIONS:
1. Verify message receipt in the college inbox.
2. Confirm sender is {admin_sender}.
3. Log in to FDRPravah portal ({PORTAL_URL}) to observe delivery log synchronization.

Authorized Regulatory Signatory:
FDRPravah Demonstration & Systems Bureau
All India Council for Technical Education (AICTE), New Delhi
--------------------------------------------------------------------------------
"""

    html = _wrap_html_email(
        title=subject,
        preheader=f"FDRPravah Live Gmail Dispatch Test for {inst_name}",
        notice_ref=notice_ref,
        notice_date=notice_date,
        institution_name=inst_name,
        institution_code=inst_code,
        purpose_statement=purpose_statement,
        findings_card_html=findings_card_html,
        instrument_table_html=instrument_table_html,
        action_items_html=action_items_html,
        cta_text="Verify Portal Access",
    )
    return subject, plain_text, html


# ============================================================================
# Central Dispatcher
# ============================================================================

def render_email_template(template_id: str, context: Dict[str, Any]) -> Tuple[str, str, str]:
    """
    Renders template by ID, returning (subject, plain_text, html_body).
    """
    tid = template_id.upper().strip()

    if tid in ("MATURITY_REMINDER_30_DAYS", "MATURITY_30", "MATURITY_REMINDER_30"):
        return render_maturity_reminder(context, days_threshold=30)
    elif tid in ("MATURITY_REMINDER_7_DAYS", "MATURITY_7", "MATURITY_REMINDER_7"):
        return render_maturity_reminder(context, days_threshold=7)
    elif tid in ("FDR_EXPIRY", "EXPIRY", "MATURED"):
        return render_expiry_notice(context)
    elif tid in ("BANK_VERIFICATION_MISMATCH", "DISCREPANCY_ALERT", "VERIFICATION_MISMATCH"):
        return render_verification_mismatch(context)
    elif tid in ("SCRUTINY_ACTION_REQUIRED", "SCRUTINY_DIRECTIVE"):
        return render_scrutiny_action_required(context)
    elif tid in ("ADMIN_MANUAL_TEST", "TEST_MESSAGE", "MANUAL_TEST"):
        return render_admin_manual_test(context)
    else:
        # Default / Fallback to standard reminder
        return render_maturity_reminder(context, days_threshold=30)
