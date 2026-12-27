"""
Google Gmail API Email Provider Adapter for AICTE FDRPravah
Uses official Google Gmail API v1 with OAuth 2.0 authorization.
Handles automatic token refresh, MIME multipart (HTML + plain-text),
safety allowlist validation in DEMO_MODE, and accurate delivery state tracking.
"""

import base64
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid

from app.adapters.notification_adapter import (
    BaseEmailProvider,
    NotificationDeliveryResult,
)
from app.core.config import get_settings
from app.models.notification import NotificationStatus

logger = logging.getLogger("aicte-fdr-portal.gmail-adapter")
settings = get_settings()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
]


class GoogleGmailApiEmailProvider(BaseEmailProvider):
    """
    Official Google Gmail API email provider using OAuth 2.0.
    Sends real emails from the authorized administrator Gmail account.
    """

    def __init__(
        self,
        token_path: Optional[str] = None,
        sender_email: Optional[str] = None,
        demo_mode: Optional[bool] = None,
        demo_allowlist: Optional[List[str]] = None,
    ):
        self.token_path = Path(token_path or settings.GMAIL_TOKEN_PATH)
        self.sender_email = sender_email or settings.GMAIL_SENDER_EMAIL
        self.demo_mode = settings.DEMO_MODE if demo_mode is None else demo_mode
        self.demo_allowlist = [
            e.strip().lower() for e in (demo_allowlist if demo_allowlist is not None else settings.DEMO_EMAIL_ALLOWLIST)
        ]

    def _get_credentials(self) -> Any:
        """
        Loads OAuth 2.0 credentials from the token path and refreshes automatically if expired.
        Raises FileNotFoundError if token file is missing.
        """
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        if not self.token_path.exists():
            # Check relative to backend root as well
            alt_path = Path("backend") / self.token_path
            if alt_path.exists():
                self.token_path = alt_path
            else:
                raise FileNotFoundError(
                    f"Gmail OAuth token file not found at '{self.token_path}'. "
                    "Run 'python scripts/authorize_gmail.py' to generate authorized credentials."
                )

        creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if creds and creds.expired and creds.refresh_token:
            logger.info("Gmail OAuth token is expired; executing automatic refresh via Google token endpoint.")
            creds.refresh(Request())
            # Persist refreshed token
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
            logger.info("Refreshed Gmail OAuth token saved to %s", self.token_path)

        return creds

    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> NotificationDeliveryResult:
        """
        Dispatches a real email via the Google Gmail API v1 messages.send endpoint.
        Enforces demo allowlist safety and MIME-compliant multipart structure.
        """
        normalized_recipient = recipient.strip().lower()

        # ABSOLUTE SAFETY GUARD 1: If EMAIL_MODE is not explicitly 'real', deliver in safe simulation mode.
        if getattr(settings, "EMAIL_MODE", "simulated").lower() != "real":
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.SIMULATED,
                provider_reference=f"SAFE-GMAIL-SIM-{uuid.uuid4().hex[:10].upper()}",
                sanitized_response={
                    "provider": "GoogleGmailApiEmailProvider",
                    "mode": "SIMULATED",
                    "recipient": normalized_recipient,
                    "delivery_note": "Safe demonstration mode active. External network transmission to real entities blocked.",
                },
            )

        # ABSOLUTE SAFETY GUARD 2: Intercept generated non-existent test domains without external API call
        if normalized_recipient.endswith((".example.edu", ".example.org", ".example.com", ".test", ".invalid")):
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.SIMULATED,
                provider_reference=f"SYNTH-DEMO-{uuid.uuid4().hex[:10].upper()}",
                sanitized_response={
                    "provider": "GoogleGmailApiEmailProvider",
                    "mode": "SIMULATED",
                    "recipient": normalized_recipient,
                    "delivery_note": "Generated non-existent demo address verified. Simulated dispatch recorded in ledger.",
                },
            )

        # 1. Safety Check: DEMO_MODE allowlist enforcement
        if self.demo_mode:
            if normalized_recipient not in self.demo_allowlist:
                logger.warning(
                    "Blocked email dispatch to '%s': recipient not on DEMO_EMAIL_ALLOWLIST while DEMO_MODE=True.",
                    normalized_recipient,
                )
                return NotificationDeliveryResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="DEMO_ALLOWLIST_BLOCKED",
                    error_message=(
                        f"Recipient '{normalized_recipient}' is not on the DEMO_EMAIL_ALLOWLIST while DEMO_MODE=True. "
                        "Configure the recipient email in DEMO_EMAIL_ALLOWLIST or register it as a demo institution."
                    ),
                    is_transient=False,
                    sanitized_response={
                        "provider": "GoogleGmailApiEmailProvider",
                        "recipient": normalized_recipient,
                        "demo_mode": True,
                        "blocked": True,
                        "allowlist": self.demo_allowlist,
                    },
                )

        # 2. Acquire Credentials
        try:
            creds = self._get_credentials()
        except FileNotFoundError as e:
            logger.error("Gmail authorization token missing: %s", e)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="GMAIL_TOKEN_MISSING",
                error_message=str(e),
                is_transient=False,
                sanitized_response={"provider": "GoogleGmailApiEmailProvider", "token_exists": False},
            )
        except Exception as e:
            logger.error("Failed to load or refresh Gmail OAuth credentials: %s", e)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="GMAIL_AUTH_REFRESH_FAILED",
                error_message=f"Failed to refresh Gmail OAuth token: {type(e).__name__} - {str(e)}",
                is_transient=False,
                sanitized_response={"provider": "GoogleGmailApiEmailProvider", "auth_error": type(e).__name__},
            )

        # 3. Resolve Sender Address
        sender_addr = self.sender_email or "admin.aicte@gmail.com"
        sender_display = "FDRPravah | AICTE Security Deposit Management"

        # 4. Construct MIME-compliant Multipart (Alternative) Message
        try:
            message = MIMEMultipart("alternative")
            message["To"] = normalized_recipient
            message["From"] = f"{sender_display} <{sender_addr}>"
            message["Subject"] = subject
            message["Reply-To"] = sender_addr

            # Plain text part (always present)
            part_plain = MIMEText(body, "plain", "utf-8")
            message.attach(part_plain)

            # HTML part (if provided)
            if html_body:
                part_html = MIMEText(html_body, "html", "utf-8")
                message.attach(part_html)

            raw_bytes = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        except Exception as e:
            logger.error("Failed to construct MIME email message: %s", e)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MIME_CONSTRUCTION_ERROR",
                error_message=f"Error building MIME email: {str(e)}",
                is_transient=False,
                sanitized_response={"provider": "GoogleGmailApiEmailProvider", "recipient": normalized_recipient},
            )

        # 5. Dispatch via Google Gmail API Client
        try:
            from googleapiclient.discovery import build
            from googleapiclient.errors import HttpError

            service = build("gmail", "v1", credentials=creds, cache_discovery=False)
            response = (
                service.users()
                .messages()
                .send(userId="me", body={"raw": raw_bytes})
                .execute()
            )

            msg_id = response.get("id")
            thread_id = response.get("threadId")
            label_ids = response.get("labelIds", [])

            logger.info(
                "Email successfully accepted by Gmail API for '%s' (Message ID: %s, Thread ID: %s).",
                normalized_recipient,
                msg_id,
                thread_id,
            )

            # Note: We record status as ACCEPTED_BY_GMAIL (not claiming confirmed inbox delivery)
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.ACCEPTED_BY_GMAIL,
                provider_reference=msg_id,
                sanitized_response={
                    "provider": "GoogleGmailApiEmailProvider",
                    "mode": "REAL",
                    "gmail_message_id": msg_id,
                    "thread_id": thread_id,
                    "label_ids": label_ids,
                    "sender_email": sender_addr,
                    "recipient": normalized_recipient,
                    "accepted_at": datetime.now(timezone.utc).isoformat(),
                    "delivery_note": "Accepted by Google Gmail API for delivery; inbox placement subject to recipient server.",
                },
            )

        except HttpError as e:
            status_code = e.resp.status if hasattr(e, "resp") and hasattr(e.resp, "status") else 500
            error_reason = e.reason if hasattr(e, "reason") else str(e)

            logger.error("Gmail API HTTP error %s for recipient '%s': %s", status_code, normalized_recipient, error_reason)

            is_transient = status_code in (429, 500, 502, 503, 504)
            err_code = (
                "GMAIL_RATE_LIMITED"
                if status_code == 429
                else ("GMAIL_AUTH_FAILED" if status_code in (401, 403) else f"GMAIL_HTTP_{status_code}")
            )

            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code=err_code,
                error_message=f"Gmail API HTTP {status_code}: {error_reason}",
                is_transient=is_transient,
                sanitized_response={
                    "provider": "GoogleGmailApiEmailProvider",
                    "http_status": status_code,
                    "error_reason": error_reason,
                    "recipient": normalized_recipient,
                },
            )

        except (TimeoutError, ConnectionError, OSError) as e:
            logger.warning("Transient network error during Gmail dispatch: %s", type(e).__name__)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="GMAIL_NETWORK_ERROR",
                error_message=f"Transient connection error connecting to Google servers: {type(e).__name__}",
                is_transient=True,
                sanitized_response={"provider": "GoogleGmailApiEmailProvider", "error": type(e).__name__},
            )

        except Exception as e:
            logger.error("Unexpected error during Gmail dispatch: %s", type(e).__name__)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="GMAIL_INTERNAL_ERROR",
                error_message=f"Unexpected error in Gmail provider: {str(e)}",
                is_transient=True,
                sanitized_response={"provider": "GoogleGmailApiEmailProvider", "error_type": type(e).__name__},
            )

    def check_health(self) -> Dict[str, Any]:
        """Probes Gmail API connection and OAuth authorization health."""
        token_exists = self.token_path.exists()
        if not token_exists:
            alt_path = Path("backend") / self.token_path
            token_exists = alt_path.exists()

        if not token_exists:
            return {
                "status": "UNCONFIGURED",
                "provider": "GoogleGmailApiEmailProvider",
                "mode": "REAL",
                "configured": False,
                "token_exists": False,
                "token_path": str(self.token_path),
                "sender_email": self.sender_email or "Not Set",
                "demo_mode": self.demo_mode,
                "allowlist_count": len(self.demo_allowlist),
                "message": "OAuth 2.0 token file not found. Run scripts/authorize_gmail.py to link the administrator account.",
            }

        try:
            creds = self._get_credentials()
            is_valid = creds and creds.valid
            scopes = list(creds.scopes or []) if creds else []

            return {
                "status": "AUTHENTICATED" if is_valid else "TOKEN_EXPIRED",
                "provider": "GoogleGmailApiEmailProvider",
                "mode": "REAL",
                "configured": True,
                "token_exists": True,
                "token_path": str(self.token_path),
                "sender_email": self.sender_email or getattr(creds, "client_id", "admin.aicte@gmail.com"),
                "scopes": scopes,
                "token_expired": creds.expired if creds else True,
                "demo_mode": self.demo_mode,
                "allowlist": self.demo_allowlist,
                "message": "Gmail API connection authenticated and ready for live demonstration dispatch.",
            }
        except Exception as e:
            return {
                "status": "ERROR",
                "provider": "GoogleGmailApiEmailProvider",
                "mode": "REAL",
                "configured": True,
                "token_exists": True,
                "token_path": str(self.token_path),
                "sender_email": self.sender_email or "Not Set",
                "demo_mode": self.demo_mode,
                "allowlist_count": len(self.demo_allowlist),
                "error": str(e),
                "message": f"Error validating Gmail credentials: {type(e).__name__}",
            }

