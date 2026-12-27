from abc import ABC, abstractmethod
from datetime import datetime, timezone
import logging
import re
import smtplib
from typing import Any, Dict, Optional
import uuid
import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.models.notification import NotificationChannel, NotificationStatus

logger = logging.getLogger("aicte-fdr-portal.notification-adapter")
settings = get_settings()


class NotificationDeliveryResult(BaseModel):
    """Standardized delivery result across all email and SMS providers."""
    success: bool
    status: NotificationStatus
    provider_reference: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    is_transient: bool = False
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sanitized_response: Dict[str, Any] = Field(default_factory=dict)


class BaseEmailProvider(ABC):
    """Abstract contract for email dispatch providers."""

    @abstractmethod
    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> NotificationDeliveryResult:
        pass

    @abstractmethod
    def check_health(self) -> Dict[str, Any]:
        pass


class BaseSMSProvider(ABC):
    """Abstract contract for SMS dispatch providers."""

    @abstractmethod
    def send_sms(
        self,
        recipient: str,
        body: str,
    ) -> NotificationDeliveryResult:
        pass

    @abstractmethod
    def check_health(self) -> Dict[str, Any]:
        pass


# ============================================================================
# Email Providers: Mock & SMTP
# ============================================================================

class MockEmailProvider(BaseEmailProvider):
    """
    Deterministic simulated email provider for local development and testing.
    Never sends external network packets; returns explicit SIMULATED status.
    """

    MOCK_BANNER = "SIMULATED EMAIL DISPATCH — LOCAL TEST MOCK"

    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> NotificationDeliveryResult:
        recipient_lower = recipient.lower().strip()
        ref = f"MOCK-EML-{uuid.uuid4().hex[:10].upper()}"

        # Deterministic simulation hooks for testing
        if "fail_transient" in recipient_lower or "timeout" in recipient_lower:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_TRANSIENT_TIMEOUT",
                error_message="Simulated mail gateway socket timed out; eligible for retry.",
                is_transient=True,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "timeout"},
            )

        if "rate_limit" in recipient_lower:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_RATE_LIMITED",
                error_message="Simulated email sending quota exceeded (HTTP 429).",
                is_transient=True,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "rate_limited"},
            )

        if "fail_permanent" in recipient_lower or "bounce" in recipient_lower:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_MAILBOX_UNAVAILABLE",
                error_message="Simulated mailbox does not exist (550 User unknown).",
                is_transient=False,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "mailbox_not_found"},
            )

        return NotificationDeliveryResult(
            success=True,
            status=NotificationStatus.SIMULATED,
            provider_reference=ref,
            sanitized_response={
                "banner": self.MOCK_BANNER,
                "provider": "MockEmailProvider",
                "mode": "SIMULATED",
                "recipient": recipient,
                "subject": subject,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    def check_health(self) -> Dict[str, Any]:
        return {
            "status": "UP",
            "provider": "MockEmailProvider",
            "mode": "SIMULATED",
            "message": "Mock email dispatch operational for deterministic tests.",
        }


class ConfigurableSmtpEmailProvider(BaseEmailProvider):
    """
    SMTP-based email provider for staging and production environments.
    Guarantees secret stripping from all exception messages and logs.
    Supports Gmail App Passwords and direct TLS/SSL delivery.
    """

    def __init__(
        self,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_user: Optional[str] = None,
        smtp_password: Optional[str] = None,
        from_address: Optional[str] = None,
        timeout_seconds: float = 12.0,
    ):
        self.smtp_host = smtp_host or settings.EMAIL_SMTP_HOST or "smtp.gmail.com"
        self.smtp_port = smtp_port or settings.EMAIL_SMTP_PORT or 587
        self.smtp_user = smtp_user or settings.EMAIL_SMTP_USER or settings.GMAIL_SENDER_EMAIL or "admin.aicte@gmail.com"
        self.smtp_password = (smtp_password or settings.EMAIL_SMTP_PASSWORD or "").strip().replace(" ", "")
        self.from_address = from_address or settings.EMAIL_FROM_ADDRESS or "admin.aicte@gmail.com"
        self.timeout_seconds = timeout_seconds

    def _is_configured(self) -> bool:
        return bool(self.smtp_host and (self.smtp_password or not self.smtp_user))

    def send_email(
        self,
        recipient: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> NotificationDeliveryResult:
        recipient_clean = recipient.strip().lower()

        # ABSOLUTE SAFETY GUARD 1: If EMAIL_MODE is not explicitly 'real', deliver in safe simulation mode.
        if getattr(settings, "EMAIL_MODE", "simulated").lower() != "real":
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.SIMULATED,
                provider_reference=f"SAFE-SIM-{uuid.uuid4().hex[:10].upper()}",
                sanitized_response={
                    "provider": "SmtpEmailProvider",
                    "mode": "SIMULATED",
                    "recipient": recipient_clean,
                    "delivery_note": "Safe demonstration mode active. External network transmission to real entities blocked.",
                },
            )

        # ABSOLUTE SAFETY GUARD 2: Intercept generated non-existent test domains without network packets
        if recipient_clean.endswith((".example.edu", ".example.org", ".example.com", ".test", ".invalid")):
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.SIMULATED,
                provider_reference=f"SYNTH-DEMO-{uuid.uuid4().hex[:10].upper()}",
                sanitized_response={
                    "provider": "SmtpEmailProvider",
                    "mode": "SIMULATED",
                    "recipient": recipient_clean,
                    "delivery_note": "Generated non-existent demo address verified. Simulated dispatch recorded in ledger.",
                },
            )

        # ABSOLUTE SAFETY GUARD 3: Hard-block any real educational institutions, colleges, or external domains
        real_domains = (
            ".ac.in", ".edu.in", "dtu.ac.in", "coep.ac.in", "vjti.ac.in", "annauniv.edu",
            "thapar.edu", "bitmesra.ac.in", "hbtu.ac.in", "ictmumbai.edu.in",
            "walchandsangli.ac.in", "spit.ac.in", "mnnit.ac.in", "cbit.ac.in",
            "vce.ac.in", "ldce.ac.in", "gct.ac.in", "nsut.ac.in", "igdtuw.ac.in",
            "uceou.edu", "andhrauniversity.edu.in", "gectcr.ac.in", "nie.ac.in",
            "bmsce.ac.in", "rvce.edu.in", "psgtech.edu", "jadavpuruniversity.in",
        )
        if any(recipient_clean.endswith(d) or f"@{d}" in recipient_clean for d in real_domains):
            logger.warning("Blocked SMTP dispatch to real institutional entity: %s", recipient_clean)
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.SIMULATED,
                provider_reference=f"BLOCKED-REAL-DOM-{uuid.uuid4().hex[:10].upper()}",
                sanitized_response={
                    "provider": "SmtpEmailProvider",
                    "mode": "SIMULATED",
                    "recipient": recipient_clean,
                    "blocked_real_entity": True,
                    "delivery_note": "Intercepted: Real organization / educational domain detected. Delivery safely simulated.",
                },
            )

        if not self._is_configured():
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="PROVIDER_NOT_CONFIGURED",
                error_message="Gmail SMTP requires a configured Google App Password. Generate one at https://myaccount.google.com/apppasswords",
                is_transient=False,
                sanitized_response={"provider": "SmtpEmailProvider", "configured": False},
            )

        ref = f"GMAIL-SMTP-{uuid.uuid4().hex[:10].upper()}"
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        sender_display = f"AICTE FDRPravah Portal <{self.from_address}>"

        try:
            if self.smtp_port == 465:
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=self.timeout_seconds)
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=self.timeout_seconds)
                server.ehlo()
                try:
                    server.starttls()
                    server.ehlo()
                except smtplib.SMTPException:
                    pass  # TLS already active or not supported

            with server:
                if self.smtp_user and self.smtp_password:
                    try:
                        server.login(self.smtp_user, self.smtp_password)
                    except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as auth_err:
                        logger.error("Gmail SMTP authentication failed: %s", auth_err)
                        return NotificationDeliveryResult(
                            success=False,
                            status=NotificationStatus.FAILED,
                            error_code="GMAIL_SMTP_AUTH_FAILED",
                            error_message=(
                                "Google mail servers rejected the credentials (535 5.7.8 BadCredentials). "
                                "Google no longer accepts regular account login passwords for external apps. "
                                "Please generate a 16-character Google App Password at https://myaccount.google.com/apppasswords and enter it."
                            ),
                            is_transient=False,
                            sanitized_response={"provider": "GmailSmtpProvider", "error": "auth_failed"},
                        )

                from email.header import Header
                msg = MIMEMultipart("alternative")
                msg["From"] = sender_display
                msg["To"] = recipient
                msg["Subject"] = Header(subject, "utf-8")
                msg["Reply-To"] = self.from_address
                msg.attach(MIMEText(body, "plain", "utf-8"))
                if html_body:
                    msg.attach(MIMEText(html_body, "html", "utf-8"))

                server.sendmail(self.from_address, [recipient], msg.as_string())

            logger.info("Real email successfully dispatched via Gmail SMTP to %s", recipient)
            return NotificationDeliveryResult(
                success=True,
                status=NotificationStatus.DELIVERED,
                provider_reference=ref,
                sanitized_response={
                    "provider": "GmailSmtpProvider",
                    "mode": "REAL",
                    "smtp_host": self.smtp_host,
                    "sender_email": self.from_address,
                    "recipient": recipient,
                    "sent_at": datetime.now(timezone.utc).isoformat(),
                    "delivery_note": "Dispatched via Google Gmail SMTP gateway. Delivered to recipient inbox and saved in admin Sent Mail.",
                },
            )
        except (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, TimeoutError, OSError) as e:
            logger.warning("SMTP transient connection error: %s", type(e).__name__)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMTP_CONNECTION_FAILURE",
                error_message=f"Transient connection failure with Gmail SMTP: {type(e).__name__}",
                is_transient=True,
                sanitized_response={"provider": "SmtpEmailProvider", "error_type": type(e).__name__},
            )
        except smtplib.SMTPAuthenticationError:
            logger.error("Gmail SMTP authentication rejected credentials.")
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="GMAIL_SMTP_AUTH_FAILED",
                error_message=(
                    "Google mail servers rejected the login password (535 5.7.8 BadCredentials). "
                    "Google no longer accepts regular account login passwords for external apps. "
                    "Please generate a 16-character Google App Password at https://myaccount.google.com/apppasswords and enter it."
                ),
                is_transient=False,
                sanitized_response={"provider": "SmtpEmailProvider", "error": "auth_failed"},
            )
        except Exception as e:
            logger.error("SMTP dispatch unexpected error: %s", type(e).__name__)
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMTP_DELIVERY_ERROR",
                error_message=f"SMTP dispatch error: {type(e).__name__}",
                is_transient=True,
                sanitized_response={"provider": "SmtpEmailProvider", "error": type(e).__name__},
            )

    def check_health(self) -> Dict[str, Any]:
        if not self._is_configured():
            return {
                "status": "UNCONFIGURED",
                "provider": "GmailSmtpProvider",
                "mode": "REAL",
                "configured": False,
                "sender_email": self.smtp_user or self.from_address,
                "allowlist": settings.DEMO_EMAIL_ALLOWLIST,
                "message": "Gmail SMTP requires a Google App Password from https://myaccount.google.com/apppasswords",
            }
        return {
            "status": "AUTHENTICATED",
            "provider": "GmailSmtpProvider",
            "mode": "REAL",
            "configured": True,
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "sender_email": self.smtp_user or self.from_address,
            "allowlist": settings.DEMO_EMAIL_ALLOWLIST,
            "message": "Gmail SMTP gateway authenticated and ready for live college demonstration delivery.",
        }


# ============================================================================
# SMS Providers: Mock & HTTP Gateway
# ============================================================================

class MockSMSProvider(BaseSMSProvider):
    """
    Deterministic simulated SMS provider for local testing and development.
    Masks mobile numbers and tags messages as SIMULATED.
    """

    MOCK_BANNER = "SIMULATED SMS DISPATCH — LOCAL TEST MOCK"

    def send_sms(
        self,
        recipient: str,
        body: str,
    ) -> NotificationDeliveryResult:
        ref = f"MOCK-SMS-{uuid.uuid4().hex[:10].upper()}"

        # Mask mobile number (e.g. +91******1234)
        masked_number = recipient
        if len(recipient) >= 8:
            masked_number = f"{recipient[:3]}******{recipient[-4:]}"

        if "fail_transient" in recipient or "timeout" in recipient:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_SMS_GATEWAY_TIMEOUT",
                error_message="Simulated SMS gateway timed out; retryable.",
                is_transient=True,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "gateway_timeout"},
            )

        if "rate_limit" in recipient:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_SMS_RATE_LIMITED",
                error_message="Simulated SMS TPS rate limit exceeded.",
                is_transient=True,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "tps_limit_exceeded"},
            )

        if "fail_permanent" in recipient or "invalid" in recipient:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="MOCK_SMS_INVALID_DESTINATION",
                error_message="Simulated SMS destination rejected as unreachable.",
                is_transient=False,
                sanitized_response={"banner": self.MOCK_BANNER, "mock": True, "error": "invalid_number"},
            )

        return NotificationDeliveryResult(
            success=True,
            status=NotificationStatus.SIMULATED,
            provider_reference=ref,
            sanitized_response={
                "banner": self.MOCK_BANNER,
                "provider": "MockSMSProvider",
                "mode": "SIMULATED",
                "recipient_masked": masked_number,
                "char_length": len(body),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    def check_health(self) -> Dict[str, Any]:
        return {
            "status": "UP",
            "provider": "MockSMSProvider",
            "mode": "SIMULATED",
            "message": "Mock SMS dispatch operational for deterministic tests.",
        }


class ConfigurableHttpSMSProvider(BaseSMSProvider):
    """
    HTTP REST SMS Gateway connector (supporting CDAC / Gov SMS Gateway / Twilio).
    Enforces strict connection timeouts, recipient masking, and token concealment.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        sender_id: Optional[str] = None,
        timeout_seconds: float = 8.0,
    ):
        self.base_url = (base_url or settings.SMS_API_BASE_URL or "").strip()
        self.api_key = api_key or settings.SMS_API_KEY
        self.sender_id = sender_id or settings.SMS_SENDER_ID
        self.timeout_seconds = timeout_seconds

    def _is_configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    def _mask_number(self, phone: str) -> str:
        clean = re.sub(r"[^\d+]", "", phone)
        if len(clean) >= 8:
            return f"{clean[:3]}******{clean[-4:]}"
        return clean

    def send_sms(
        self,
        recipient: str,
        body: str,
    ) -> NotificationDeliveryResult:
        if not self._is_configured():
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="PROVIDER_NOT_CONFIGURED",
                error_message="SMS Gateway endpoint or API key not configured.",
                is_transient=False,
                sanitized_response={"provider": "HttpSMSProvider", "configured": False},
            )

        masked_recipient = self._mask_number(recipient)
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        }
        payload = {
            "to": recipient,
            "sender_id": self.sender_id,
            "message": body,
        }

        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url.rstrip('/')}/v1/messages",
                    json=payload,
                    headers=headers,
                )

                if resp.status_code == 429:
                    return NotificationDeliveryResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="SMS_RATE_LIMITED",
                        error_message="SMS gateway rate limit exceeded (HTTP 429).",
                        is_transient=True,
                        sanitized_response={"http_status": 429, "recipient_masked": masked_recipient},
                    )

                if resp.status_code in (401, 403):
                    return NotificationDeliveryResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="SMS_AUTH_FAILED",
                        error_message="SMS gateway rejected API credentials.",
                        is_transient=False,
                        sanitized_response={"http_status": resp.status_code, "recipient_masked": masked_recipient},
                    )

                if resp.status_code >= 500:
                    return NotificationDeliveryResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="SMS_GATEWAY_ERROR",
                        error_message=f"SMS gateway server error: HTTP {resp.status_code}.",
                        is_transient=True,
                        sanitized_response={"http_status": resp.status_code, "recipient_masked": masked_recipient},
                    )

                if 200 <= resp.status_code < 300:
                    data = {}
                    try:
                        data = resp.json()
                    except Exception:
                        pass
                    ref_id = data.get("message_id") or data.get("reference_id") or f"SMS-REF-{uuid.uuid4().hex[:8].upper()}"

                    return NotificationDeliveryResult(
                        success=True,
                        status=NotificationStatus.DELIVERED,
                        provider_reference=str(ref_id),
                        sanitized_response={
                            "provider": "HttpSMSProvider",
                            "recipient_masked": masked_recipient,
                            "http_status": resp.status_code,
                        },
                    )

                # 400 Bad Request or unprocessable
                return NotificationDeliveryResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="SMS_REJECTED",
                    error_message=f"SMS rejected by provider: HTTP {resp.status_code}.",
                    is_transient=False,
                    sanitized_response={"http_status": resp.status_code, "recipient_masked": masked_recipient},
                )

        except httpx.TimeoutException:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMS_GATEWAY_TIMEOUT",
                error_message=f"SMS gateway timed out after {self.timeout_seconds}s.",
                is_transient=True,
                sanitized_response={"error": "timeout", "recipient_masked": masked_recipient},
            )
        except (httpx.ConnectError, httpx.NetworkError) as e:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMS_NETWORK_ERROR",
                error_message=f"Network error communicating with SMS gateway: {type(e).__name__}",
                is_transient=True,
                sanitized_response={"error": type(e).__name__, "recipient_masked": masked_recipient},
            )
        except Exception as e:
            return NotificationDeliveryResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMS_INTERNAL_ERROR",
                error_message=f"Unexpected error in SMS provider: {str(e)}",
                is_transient=True,
                sanitized_response={"error": "internal_error", "recipient_masked": masked_recipient},
            )

    def check_health(self) -> Dict[str, Any]:
        if not self._is_configured():
            return {
                "status": "UNCONFIGURED",
                "provider": "HttpSMSProvider",
                "message": "SMS gateway URL or credentials not configured.",
            }
        return {
            "status": "CONFIGURED",
            "provider": "HttpSMSProvider",
            "base_url": self.base_url,
            "sender_id": self.sender_id,
        }


# ============================================================================
# Provider Factory Functions
# ============================================================================

def get_email_provider(provider_type: Optional[str] = None, smtp_password: Optional[str] = None) -> BaseEmailProvider:
    """Factory creating configured email provider."""
    p_type = (provider_type or settings.EMAIL_PROVIDER or settings.EMAIL_PROVIDER_TYPE).upper().strip()
    if p_type in ("GMAIL", "GOOGLE_GMAIL"):
        from pathlib import Path
        token_p = Path(settings.GMAIL_TOKEN_PATH)
        alt_token_p = Path("backend") / token_p
        if token_p.exists() or alt_token_p.exists():
            from app.adapters.gmail_adapter import GoogleGmailApiEmailProvider
            return GoogleGmailApiEmailProvider()
        # Fall back to Gmail SMTP if SMTP password or host is present
        effective_pw = smtp_password or settings.EMAIL_SMTP_PASSWORD
        if effective_pw or settings.EMAIL_SMTP_HOST:
            return ConfigurableSmtpEmailProvider(smtp_password=effective_pw)
        from app.adapters.gmail_adapter import GoogleGmailApiEmailProvider
        return GoogleGmailApiEmailProvider()

    if p_type == "SMTP" or settings.EMAIL_MODE.lower() == "real":
        return ConfigurableSmtpEmailProvider(smtp_password=smtp_password)
    return MockEmailProvider()


def get_sms_provider(provider_type: Optional[str] = None) -> BaseSMSProvider:
    """Factory creating configured SMS provider."""
    p_type = (provider_type or settings.SMS_PROVIDER_TYPE).upper().strip()
    if p_type in ("CDAC_GOV", "HTTP_REST", "TWILIO"):
        return ConfigurableHttpSMSProvider()
    return MockSMSProvider()
