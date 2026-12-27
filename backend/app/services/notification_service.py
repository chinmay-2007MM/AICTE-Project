from datetime import datetime, timedelta, timezone
import hashlib
import logging
import re
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.notification_adapter import (
    MockEmailProvider,
    MockSMSProvider,
    NotificationDeliveryResult,
    get_email_provider,
    get_sms_provider,
)
from app.core.config import get_settings
from app.models.fdr import FDRInstrument
from app.models.institution import Institution
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import User, UserRole
from app.services.audit_service import record_audit_event

logger = logging.getLogger("aicte-fdr-portal.notification-service")
settings = get_settings()

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
PHONE_DIGITS_REGEX = re.compile(r"[^\d+]")


class NotificationService:
    """
    Core service managing reliable notification delivery, idempotency, bounded retries,
    multi-tenant scoping, and audit logging.
    """

    # ========================================================================
    # Validation & Normalization Helpers
    # ========================================================================

    @staticmethod
    def normalize_and_validate_email(email: str) -> Optional[str]:
        """Validates and lowercases email address; returns None if invalid."""
        if not email or not isinstance(email, str):
            return None
        cleaned = email.strip().lower()
        if EMAIL_REGEX.match(cleaned):
            return cleaned
        return None

    @staticmethod
    def normalize_and_validate_phone(phone: str) -> Optional[str]:
        """
        Validates mobile number and normalizes into E.164 / Indian mobile format (+91...).
        Returns None if invalid.
        """
        if not phone or not isinstance(phone, str):
            return None
        clean = PHONE_DIGITS_REGEX.sub("", phone.strip())
        # Remove leading zero if present
        if clean.startswith("0") and len(clean) == 11:
            clean = clean[1:]
        # 10-digit Indian mobile
        if len(clean) == 10 and clean.isdigit():
            return f"+91{clean}"
        # Standard E.164 with country code (+ followed by 10-15 digits)
        if clean.startswith("+") and 11 <= len(clean) <= 16 and clean[1:].isdigit():
            return clean
        if len(clean) == 12 and clean.startswith("91") and clean.isdigit():
            return f"+{clean}"
        return None

    @staticmethod
    def sanitize_sms_body(body: str, fdr_number: Optional[str] = None) -> str:
        """
        Ensures SMS text does not contain secret tokens or passwords,
        and masks full FDR numbers to preserve data confidentiality.
        """
        text = body.strip()
        if fdr_number and len(fdr_number) > 4:
            masked = f"***{fdr_number[-4:]}"
            text = text.replace(fdr_number, masked)
        # Strip potential secrets
        text = re.sub(r"(?i)(password|secret|bearer|key)=\S+", "[REDACTED]", text)
        return text

    # ========================================================================
    # Enqueue Notification (Idempotent)
    # ========================================================================

    def enqueue_notification(
        self,
        db: Session,
        recipient: str,
        channel: NotificationChannel,
        event_type: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
        sender_email: Optional[str] = None,
        template_id: Optional[str] = None,
        template_version: Optional[str] = "1.0",
        fdr_id: Optional[uuid.UUID] = None,
        institution_id: Optional[uuid.UUID] = None,
        idempotency_key: Optional[str] = None,
        max_attempts: Optional[int] = None,
    ) -> Notification:
        """
        Persists a notification record in QUEUED state.
        Enforces idempotency: if a notification with the same idempotency key exists,
        returns the existing notification without creating a duplicate.
        """
        channel_val = channel.value if isinstance(channel, NotificationChannel) else str(channel)
        max_att = max_attempts or settings.NOTIFICATION_MAX_RETRIES

        # Validate & Normalize recipient
        is_valid = True
        normalized_recipient = recipient.strip()

        if channel_val == NotificationChannel.EMAIL.value:
            norm_email = self.normalize_and_validate_email(recipient)
            if norm_email:
                normalized_recipient = norm_email
            else:
                is_valid = False
        else:  # SMS
            norm_phone = self.normalize_and_validate_phone(recipient)
            if norm_phone:
                normalized_recipient = norm_phone
            else:
                is_valid = False

        # Generate deterministic idempotency key if not provided
        if not idempotency_key:
            raw_key = f"{channel_val}:{event_type}:{fdr_id or 'none'}:{normalized_recipient}"
            idempotency_key = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

        # Check existing idempotency
        existing = db.execute(
            select(Notification).where(Notification.idempotency_key == idempotency_key)
        ).scalars().first()

        if existing:
            logger.info("Notification idempotency hit for key %s; returning existing record.", idempotency_key)
            return existing

        # Determine initial status
        initial_status = NotificationStatus.QUEUED.value
        err_code = None
        err_msg = None
        if not is_valid:
            initial_status = NotificationStatus.FAILED.value
            err_code = "INVALID_RECIPIENT"
            err_msg = f"Recipient '{recipient}' failed validation for channel {channel_val}."

        sanitized_body = body
        if channel_val == NotificationChannel.SMS.value:
            sanitized_body = self.sanitize_sms_body(body)

        notification = Notification(
            id=uuid.uuid4(),
            fdr_id=fdr_id,
            institution_id=institution_id,
            recipient=normalized_recipient,
            channel=channel_val,
            event_type=event_type,
            subject=subject,
            body=sanitized_body,
            html_body=html_body,
            sender_email=sender_email,
            template_id=template_id,
            template_version=template_version,
            status=initial_status,
            attempt_count=0,
            max_attempts=max_att,
            idempotency_key=idempotency_key,
            provider_type=settings.EMAIL_PROVIDER if channel_val == NotificationChannel.EMAIL.value else settings.SMS_PROVIDER_TYPE,
            error_code=err_code,
            error_message=err_msg,
            next_retry_at=datetime.now(timezone.utc) if is_valid else None,
        )
        db.add(notification)
        db.flush()
        return notification

    # ========================================================================
    # Dispatch Single Notification with Concurrency Row Lock
    # ========================================================================

    def dispatch_notification(
        self,
        db: Session,
        notification_id: uuid.UUID,
        smtp_password: Optional[str] = None,
    ) -> Notification:
        """
        Dispatches a queued notification to the appropriate provider under a PostgreSQL row lock.
        Handles bounded retries and exponential backoff on transient errors.
        """
        # Row lock to prevent race conditions during concurrent worker execution
        notification = db.execute(
            select(Notification)
            .where(Notification.id == notification_id)
            .with_for_update()
        ).scalars().first()

        if not notification:
            raise ValueError(f"Notification with ID {notification_id} not found.")

        # Guard: Check if already terminal or max attempts exceeded
        if notification.status in (NotificationStatus.DELIVERED.value, NotificationStatus.SIMULATED.value):
            return notification
        if notification.status == NotificationStatus.FAILED.value and notification.attempt_count >= notification.max_attempts:
            return notification

        # Resolve provider
        channel = notification.channel
        if channel == NotificationChannel.EMAIL.value:
            provider = get_email_provider(smtp_password=smtp_password)
            res = provider.send_email(
                recipient=notification.recipient,
                subject=notification.subject,
                body=notification.body,
                html_body=notification.html_body,
            )
        else:
            provider = get_sms_provider()
            res = provider.send_sms(
                recipient=notification.recipient,
                body=notification.body,
            )

        notification.attempt_count += 1
        notification.sanitized_response = res.sanitized_response
        notification.provider_type = type(provider).__name__
        if not notification.sender_email and res.sanitized_response.get("sender_email"):
            notification.sender_email = res.sanitized_response.get("sender_email")

        if res.success:
            notification.status = res.status.value
            notification.sent_at = res.checked_at
            notification.provider_reference = res.provider_reference
            notification.next_retry_at = None
            notification.error_code = None
            notification.error_message = None
        else:
            # Handle failure
            notification.error_code = res.error_code
            notification.error_message = res.error_message

            if res.is_transient and notification.attempt_count < notification.max_attempts:
                # Transient error: schedule exponential backoff retry
                notification.status = NotificationStatus.ATTEMPTED.value
                backoff_base = settings.NOTIFICATION_RETRY_BACKOFF_SECONDS
                backoff_secs = backoff_base * (2 ** (notification.attempt_count - 1))
                notification.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_secs)
                logger.warning(
                    "Notification %s transient failure (%s). Scheduled retry in %ss (attempt %s/%s).",
                    notification.id,
                    res.error_code,
                    backoff_secs,
                    notification.attempt_count,
                    notification.max_attempts,
                )
            else:
                # Permanent failure or max attempts exhausted
                notification.status = NotificationStatus.FAILED.value
                notification.next_retry_at = None
                logger.error(
                    "Notification %s permanently failed (%s) after %s attempts.",
                    notification.id,
                    res.error_code,
                    notification.attempt_count,
                )

        db.flush()
        return notification

    # ========================================================================
    # Batch Processing / Safe Recovery
    # ========================================================================

    def process_pending_batch(
        self,
        db: Session,
        batch_size: int = 50,
    ) -> Dict[str, Any]:
        """
        Scans for pending (QUEUED / ATTEMPTED) notifications eligible for dispatch or retry.
        Safely recovers pending work across backend restarts.
        """
        now = datetime.now(timezone.utc)
        query = (
            select(Notification.id)
            .where(
                Notification.status.in_([NotificationStatus.QUEUED.value, NotificationStatus.ATTEMPTED.value]),
                Notification.attempt_count < Notification.max_attempts,
                (Notification.next_retry_at.is_(None)) | (Notification.next_retry_at <= now),
            )
            .order_by(Notification.created_at.asc())
            .limit(batch_size)
        )
        candidate_ids = list(db.execute(query).scalars().all())

        delivered = 0
        simulated = 0
        retried = 0
        failed = 0

        for nid in candidate_ids:
            try:
                updated = self.dispatch_notification(db=db, notification_id=nid)
                if updated.status == NotificationStatus.DELIVERED.value:
                    delivered += 1
                elif updated.status == NotificationStatus.SIMULATED.value:
                    simulated += 1
                elif updated.status == NotificationStatus.ATTEMPTED.value:
                    retried += 1
                else:
                    failed += 1
            except Exception as e:
                logger.error("Error dispatching notification %s in batch: %s", nid, e)
                failed += 1

        db.commit()

        return {
            "scanned_count": len(candidate_ids),
            "delivered_count": delivered,
            "simulated_count": simulated,
            "retried_count": retried,
            "failed_count": failed,
        }

    # ========================================================================
    # Manual Retry Action
    # ========================================================================

    def retry_notification(
        self,
        db: Session,
        notification_id: uuid.UUID,
        actor: User,
    ) -> Notification:
        """
        Allows an authorized officer or admin to manually retry an eligible failed notification.
        """
        notification = db.get(Notification, notification_id)
        if not notification:
            raise ValueError("Notification not found.")

        # Reset for retry
        notification.status = NotificationStatus.QUEUED.value
        notification.next_retry_at = datetime.now(timezone.utc)
        notification.error_code = None
        notification.error_message = None
        db.flush()

        record_audit_event(
            db=db,
            action="NOTIFICATION_MANUAL_RETRY_TRIGGERED",
            target_type="notification",
            target_id=str(notification.id),
            actor=actor,
            event_metadata={
                "channel": notification.channel,
                "recipient": notification.recipient,
                "attempt_count": notification.attempt_count,
            },
        )

        return self.dispatch_notification(db=db, notification_id=notification.id)

    # ========================================================================
    # Maturity Reminder Generation for FDR Instruments
    # ========================================================================

    def create_maturity_reminders_for_fdr(
        self,
        db: Session,
        fdr: FDRInstrument,
        threshold_days: int,
    ) -> List[Notification]:
        """
        Generates idempotent email and SMS reminder notifications for an FDR instrument
        approaching its maturity threshold (e.g. 90, 60, 30 days).
        """
        event_type = (
            f"MATURITY_REMINDER_{threshold_days}_DAYS"
            if threshold_days > 0
            else ("MATURED" if threshold_days == 0 else "OVERDUE")
        )

        # 1. Identify recipient stakeholders for the institution
        users = list(
            db.execute(
                select(User).where(
                    User.institution_id == fdr.institution_id,
                    User.role == UserRole.INSTITUTION_STAFF.value,
                    User.is_active == True,
                )
            ).scalars().all()
        )

        # Also retrieve institution contact details
        inst = db.get(Institution, fdr.institution_id) if fdr.institution_id else None

        recipient_emails = set()
        recipient_phones = set()

        for u in users:
            if u.email:
                recipient_emails.add(u.email)

        if inst:
            if getattr(inst, "accounts_officer_email", None):
                recipient_emails.add(inst.accounts_officer_email)
            if getattr(inst, "principal_email", None):
                recipient_emails.add(inst.principal_email)
            if inst.contact_email:
                recipient_emails.add(inst.contact_email)
            if inst.contact_phone:
                recipient_phones.add(inst.contact_phone)
            # If email notifications explicitly disabled for this institution, suppress
            if getattr(inst, "email_notification_enabled", True) is False:
                recipient_emails.clear()
            if getattr(inst, "sms_notification_enabled", True) is False:
                recipient_phones.clear()

        # If no institutional recipient, ensure central alert queue receives it
        if not recipient_emails and getattr(inst, "email_notification_enabled", True) is not False:
            recipient_emails.add(settings.EMAIL_FROM_ADDRESS)
        if not recipient_phones and getattr(inst, "sms_notification_enabled", True) is not False:
            recipient_phones.add("+919810000001")

        notifications: List[Notification] = []
        due_str = fdr.maturity_date.isoformat() if hasattr(fdr.maturity_date, "isoformat") else str(fdr.maturity_date)
        inst_name = inst.institution_name if inst else "Educational Institution"

        # 2. Enqueue & Immediately Dispatch Official Email reminders
        from app.services.email_template_service import render_email_template
        tmpl_id = (
            "MATURITY_REMINDER_30_DAYS" if threshold_days >= 20
            else ("MATURITY_REMINDER_7_DAYS" if threshold_days > 0 else "FDR_EXPIRY")
        )

        for email in recipient_emails:
            context = {
                "institution_name": inst_name,
                "institution_code": inst.institution_code if inst else "AICTE-INST",
                "recipient": email,
                "admin_sender": settings.GMAIL_SENDER_EMAIL or "admin.aicte@gmail.com",
                "fdr_number": fdr.fdr_number,
                "reference_number": fdr.reference_number,
                "bank_name": fdr.bank_name,
                "branch_name": fdr.branch_name or "Main Branch",
                "principal_amount": fdr.principal_amount,
                "maturity_date": due_str,
                "timestamp": datetime.now(timezone.utc).strftime("%d-%b-%Y %H:%M:%S UTC"),
            }
            subject, plain_body, html_body = render_email_template(tmpl_id, context)
            raw_idem = f"MATURITY_{threshold_days}:{fdr.id}:{due_str}:EMAIL:{email.lower().strip()}"
            idem_key = hashlib.sha256(raw_idem.encode()).hexdigest()

            notif = self.enqueue_notification(
                db=db,
                recipient=email,
                channel=NotificationChannel.EMAIL,
                event_type=event_type,
                subject=subject,
                body=plain_body,
                html_body=html_body,
                sender_email=context["admin_sender"],
                template_id=tmpl_id,
                template_version="1.0",
                fdr_id=fdr.id,
                institution_id=fdr.institution_id,
                idempotency_key=idem_key,
            )
            if notif.status == NotificationStatus.QUEUED.value:
                notif = self.dispatch_notification(db=db, notification_id=notif.id)
            notifications.append(notif)

        # 3. Enqueue & Immediately Dispatch Official SMS reminders (with masked numbers & zero secret leakage)
        for phone in recipient_phones:
            masked_fdr = f"***{fdr.fdr_number[-4:]}" if len(fdr.fdr_number) > 4 else fdr.fdr_number
            sms_body = (
                f"AICTE Alert [{inst_name[:28]}]: FDR {masked_fdr} (Ref: {fdr.reference_number}) "
                f"matures on {due_str}. Please renew or submit release on the official AICTE portal."
            )
            raw_idem = f"MATURITY_{threshold_days}:{fdr.id}:{due_str}:SMS:{phone.strip()}"
            idem_key = hashlib.sha256(raw_idem.encode()).hexdigest()

            notif = self.enqueue_notification(
                db=db,
                recipient=phone,
                channel=NotificationChannel.SMS,
                event_type=event_type,
                subject=f"AICTE Official SMS Alert ({threshold_days}d)",
                body=sms_body,
                fdr_id=fdr.id,
                institution_id=fdr.institution_id,
                idempotency_key=idem_key,
            )
            if notif.status == NotificationStatus.QUEUED.value:
                notif = self.dispatch_notification(db=db, notification_id=notif.id)
            notifications.append(notif)

        return notifications

    def trigger_official_institute_communication(
        self,
        db: Session,
        fdr: FDRInstrument,
        event_type: str = "OFFICIAL_INSTITUTE_ALERT",
        custom_note: Optional[str] = None,
        actor: Optional[User] = None,
    ) -> Dict[str, Any]:
        """
        Triggers immediate Email and SMS notifications directly to the respective educational
        institution's official communication channels (Institution.contact_email & Institution.contact_phone).
        """
        inst = db.get(Institution, fdr.institution_id) if fdr.institution_id else None
        inst_name = inst.institution_name if inst else "Registered AICTE Institution"
        inst_code = inst.institution_code if inst else "AICTE-INST"

        # Resolve official email & phone for the institution
        official_email = inst.contact_email if (inst and inst.contact_email) else None
        official_phone = inst.contact_phone if (inst and inst.contact_phone) else None

        if not official_email:
            staff_user = db.execute(
                select(User).where(
                    User.institution_id == fdr.institution_id,
                    User.is_active == True,
                )
            ).scalars().first()
            official_email = staff_user.email if (staff_user and staff_user.email) else settings.EMAIL_FROM_ADDRESS

        if not official_phone:
            official_phone = "+919810000001"

        due_str = fdr.maturity_date.isoformat() if hasattr(fdr.maturity_date, "isoformat") else str(fdr.maturity_date)
        days_rem = (fdr.maturity_date - datetime.now(timezone.utc).date()).days
        timestamp_token = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

        note_clause = f"\nCompliance Directive: {custom_note}\n" if custom_note else ""

        # 1. Enqueue & Dispatch Official Email
        email_subject = f"[AICTE Official Notice] {inst_name} ({inst_code}) — FDR {fdr.fdr_number} Compliance Schedule"
        email_body = (
            f"To,\n"
            f"The Principal / Registrar,\n"
            f"{inst_name} ({inst_code})\n"
            f"Official Email Channel: {official_email}\n\n"
            f"Subject: Official AICTE Security Deposit & FDR Maturity / Compliance Notification\n\n"
            f"Dear Institutional Authority,\n\n"
            f"Please take note of the following Fixed Deposit Receipt registered under AICTE Regulatory Norms:\n"
            f"- Portal Reference : {fdr.reference_number}\n"
            f"- FDR Number       : {fdr.fdr_number}\n"
            f"- Issuing Bank     : {fdr.bank_name} ({fdr.branch_name or 'Main Branch'})\n"
            f"- Principal Amount : ₹{float(fdr.principal_amount):,.2f}\n"
            f"- Maturity Date    : {due_str} ({days_rem} days from today)\n"
            f"- Current Status   : {fdr.status.value}\n"
            f"{note_clause}\n"
            f"Kindly log in to the AICTE FDRPravah Portal to complete required renewal or compliance actions.\n\n"
            f"Regards,\n"
            f"Member Secretary, AICTE New Delhi"
        )

        email_idem = hashlib.sha256(
            f"OFFICIAL_EMAIL:{fdr.id}:{official_email}:{event_type}:{timestamp_token}".encode("utf-8")
        ).hexdigest()
        email_notif = self.enqueue_notification(
            db=db,
            recipient=official_email,
            channel=NotificationChannel.EMAIL,
            event_type=event_type,
            subject=email_subject,
            body=email_body,
            fdr_id=fdr.id,
            institution_id=fdr.institution_id,
            idempotency_key=email_idem,
        )
        if email_notif.status == NotificationStatus.QUEUED.value:
            email_notif = self.dispatch_notification(db=db, notification_id=email_notif.id)

        # 2. Enqueue & Dispatch Official SMS
        masked_fdr = f"***{fdr.fdr_number[-4:]}" if len(fdr.fdr_number) > 4 else fdr.fdr_number
        sms_body = (
            f"AICTE Official Alert [{inst_code}]: FDR {masked_fdr} (Ref {fdr.reference_number}) "
            f"of INR {float(fdr.principal_amount):,.0f} matures on {due_str}. "
            f"{custom_note or 'Check official email & AICTE portal immediately.'}"
        )
        sms_idem = hashlib.sha256(
            f"OFFICIAL_SMS:{fdr.id}:{official_phone}:{event_type}:{timestamp_token}".encode("utf-8")
        ).hexdigest()
        sms_notif = self.enqueue_notification(
            db=db,
            recipient=official_phone,
            channel=NotificationChannel.SMS,
            event_type=event_type,
            subject=f"AICTE Official SMS [{inst_code}]",
            body=sms_body,
            fdr_id=fdr.id,
            institution_id=fdr.institution_id,
            idempotency_key=sms_idem,
        )
        if sms_notif.status == NotificationStatus.QUEUED.value:
            sms_notif = self.dispatch_notification(db=db, notification_id=sms_notif.id)

        record_audit_event(
            db=db,
            action="INSTITUTE_OFFICIAL_EMAIL_SMS_TRIGGERED",
            target_type="fdr",
            target_id=str(fdr.id),
            actor=actor,
            event_metadata={
                "fdr_id": str(fdr.id),
                "reference_number": fdr.reference_number,
                "institution_id": str(fdr.institution_id),
                "institution_name": inst_name,
                "official_email": email_notif.recipient,
                "email_status": email_notif.status,
                "official_phone": sms_notif.recipient,
                "sms_status": sms_notif.status,
                "event_type": event_type,
            },
        )
        db.commit()
        db.refresh(email_notif)
        db.refresh(sms_notif)

        return {
            "fdr_id": str(fdr.id),
            "reference_number": fdr.reference_number,
            "fdr_number": fdr.fdr_number,
            "institution_id": str(fdr.institution_id),
            "institution_name": inst_name,
            "institution_code": inst_code,
            "official_email": email_notif.recipient,
            "official_phone": sms_notif.recipient,
            "email_notification": {
                "id": str(email_notif.id),
                "channel": email_notif.channel,
                "recipient": email_notif.recipient,
                "status": email_notif.status,
                "sent_at": email_notif.sent_at.isoformat() if email_notif.sent_at else None,
            },
            "sms_notification": {
                "id": str(sms_notif.id),
                "channel": sms_notif.channel,
                "recipient": sms_notif.recipient,
                "status": sms_notif.status,
                "sent_at": sms_notif.sent_at.isoformat() if sms_notif.sent_at else None,
            },
            "message": f"Official Email ({email_notif.recipient}) and SMS ({sms_notif.recipient}) triggered for {inst_name}.",
        }

    # ========================================================================
    # Manual Real Demonstration Test Email
    # ========================================================================

    def send_manual_test_email(
        self,
        db: Session,
        institution_id: Optional[uuid.UUID] = None,
        template_id: str = "ADMIN_MANUAL_TEST",
        target_contact: str = "accounts_officer",
        custom_note: Optional[str] = None,
        custom_recipient: Optional[str] = None,
        app_password: Optional[str] = None,
        actor: Optional[User] = None,
    ) -> Dict[str, Any]:
        """
        Sends an immediate real test email via the configured provider (Google Gmail API or Mock),
        strictly routed to the specified institution's contact or custom recipient.
        Enforces DEMO_EMAIL_ALLOWLIST when DEMO_MODE=True.
        """
        from app.services.email_template_service import render_email_template

        inst = db.get(Institution, institution_id) if institution_id else None

        # 1. Resolve recipient
        recipient = None
        if custom_recipient:
            recipient = custom_recipient.strip().lower()
        elif inst:
            if target_contact == "principal" and getattr(inst, "principal_email", None):
                recipient = inst.principal_email.strip().lower()
            elif target_contact == "accounts_officer" and getattr(inst, "accounts_officer_email", None):
                recipient = inst.accounts_officer_email.strip().lower()
            elif inst.contact_email:
                recipient = inst.contact_email.strip().lower()
            else:
                staff_user = db.execute(
                    select(User).where(User.institution_id == inst.id, User.is_active == True)
                ).scalars().first()
                if staff_user and staff_user.email:
                    recipient = staff_user.email.strip().lower()

        if not recipient:
            if settings.DEMO_EMAIL_ALLOWLIST:
                recipient = settings.DEMO_EMAIL_ALLOWLIST[0]
            else:
                recipient = "accounts@coep.example.edu"

        # Validate recipient email format
        norm_email = self.normalize_and_validate_email(recipient)
        if not norm_email:
            raise ValueError(f"Invalid email address '{recipient}'.")
        recipient = norm_email

        # 2. Safety Check in DEMO_MODE: Allow generated demo test domains and allowlisted demo inboxes
        if settings.DEMO_MODE:
            allowed = [e.lower().strip() for e in settings.DEMO_EMAIL_ALLOWLIST]
            is_synthetic_test = recipient.endswith((".example.edu", ".example.org", ".example.com", ".test", ".invalid"))
            if recipient not in allowed and not is_synthetic_test:
                raise ValueError(
                    f"Recipient '{recipient}' is blocked in DEMO_MODE to prevent transmission to real external organizations. "
                    f"Use generated demonstration addresses (e.g. accounts@coep.example.edu) or allowlisted entries."
                )

        # 3. Assemble Context & Sample FDR Data
        sample_fdr = None
        if inst:
            sample_fdr = db.execute(
                select(FDRInstrument).where(FDRInstrument.institution_id == inst.id)
            ).scalars().first()
        if not sample_fdr:
            sample_fdr = db.execute(select(FDRInstrument)).scalars().first()

        inst_name = inst.institution_name if inst else "College of Engineering Pune (COEP)"
        inst_code = inst.institution_code if inst else "COEP-DEMO-01"
        admin_sender = settings.GMAIL_SENDER_EMAIL or "admin.aicte@gmail.com"

        context = {
            "institution_name": inst_name,
            "institution_code": inst_code,
            "recipient": recipient,
            "target_role": "Accounts Officer" if target_contact == "accounts_officer" else "Principal / Director",
            "admin_sender": admin_sender,
            "test_note": custom_note or "FDRPravah real-time live demonstration for SIH 2026 evaluation.",
            "fdr_number": sample_fdr.fdr_number if sample_fdr else "2522552525252",
            "reference_number": sample_fdr.reference_number if sample_fdr else "FDR-DEMO-2026-001",
            "bank_name": sample_fdr.bank_name if sample_fdr else "State Bank of India",
            "branch_name": sample_fdr.branch_name if sample_fdr else "Main Campus Branch",
            "principal_amount": float(sample_fdr.principal_amount) if sample_fdr else 2500000.0,
            "maturity_date": sample_fdr.maturity_date if sample_fdr else "2029-10-24",
            "discrepancy_details": "Interest rate mismatch: Document declared 6.75% p.a., bank verified 6.25% p.a.",
            "action_required": "Please review discrepancy details and upload supporting certificate.",
            "deadline_date": (datetime.now(timezone.utc) + timedelta(days=15)).strftime("%d-%b-%Y"),
            "timestamp": datetime.now(timezone.utc).strftime("%d-%b-%Y %H:%M:%S UTC"),
        }

        # 4. Render Template
        subject, plain_text, html_body = render_email_template(template_id, context)

        # 5. Enqueue and dispatch immediately
        idem_key = f"TEST_EMAIL:{uuid.uuid4().hex}"
        notif = self.enqueue_notification(
            db=db,
            recipient=recipient,
            channel=NotificationChannel.EMAIL,
            event_type=f"MANUAL_TEST_{template_id}",
            subject=subject,
            body=plain_text,
            html_body=html_body,
            sender_email=admin_sender,
            template_id=template_id,
            template_version="1.0",
            fdr_id=sample_fdr.id if sample_fdr else None,
            institution_id=inst.id if inst else None,
            idempotency_key=idem_key,
        )

        clean_pw = app_password.strip().replace(" ", "") if app_password else None
        dispatched = self.dispatch_notification(db=db, notification_id=notif.id, smtp_password=clean_pw)

        # If live dispatch succeeded and a new app_password was supplied, remember it in runtime settings
        if clean_pw and dispatched.status in (NotificationStatus.DELIVERED.value, NotificationStatus.ACCEPTED_BY_GMAIL.value):
            settings.EMAIL_SMTP_PASSWORD = clean_pw
            logger.info("Successfully persisted authenticated Gmail credentials in application settings.")

        # 6. Record Audit Event
        record_audit_event(
            db=db,
            action="NOTIFICATION_MANUAL_TEST_SENT",
            target_type="notification",
            target_id=str(dispatched.id),
            actor=actor,
            event_metadata={
                "recipient": recipient,
                "template_id": template_id,
                "status": dispatched.status,
                "provider_reference": dispatched.provider_reference,
                "provider_type": dispatched.provider_type,
                "institution_id": str(inst.id) if inst else None,
                "institution_name": inst_name,
            },
        )
        db.commit()
        db.refresh(dispatched)

        if dispatched.status in (NotificationStatus.ACCEPTED_BY_GMAIL.value, NotificationStatus.DELIVERED.value):
            result_msg = f"Real demonstration email successfully delivered to {recipient} via Google Mail."
        elif dispatched.status == NotificationStatus.SIMULATED.value:
            result_msg = f"Notice: Demonstration email generated in SIMULATED mode for {recipient}."
        else:
            result_msg = f"Delivery failed: {dispatched.error_message or 'Authentication or network error'}"

        return {
            "notification_id": str(dispatched.id),
            "recipient": dispatched.recipient,
            "sender_email": dispatched.sender_email or admin_sender,
            "status": dispatched.status,
            "provider_type": dispatched.provider_type,
            "provider_reference": dispatched.provider_reference,
            "template_id": template_id,
            "subject": dispatched.subject,
            "sent_at": dispatched.sent_at.isoformat() if dispatched.sent_at else None,
            "error_code": dispatched.error_code,
            "error_message": dispatched.error_message,
            "sanitized_response": dispatched.sanitized_response,
            "message": result_msg,
        }

    # ========================================================================
    # Provider Diagnostics
    # ========================================================================

    def get_provider_status(self) -> Dict[str, Any]:
        """Returns diagnostic health and simulation status of email and SMS providers."""
        email_prov = get_email_provider()
        sms_prov = get_sms_provider()

        gmail_health = {}
        if hasattr(email_prov, "check_health"):
            try:
                gmail_health = email_prov.check_health()
            except Exception as e:
                gmail_health = {"status": "ERROR", "error": str(e)}

        return {
            "email_provider": {
                "type": settings.EMAIL_PROVIDER,
                "mode": settings.EMAIL_MODE,
                "is_simulated": isinstance(email_prov, MockEmailProvider),
                "health": gmail_health,
                "sender_email": settings.GMAIL_SENDER_EMAIL or "admin.aicte@gmail.com",
                "demo_mode": settings.DEMO_MODE,
                "demo_allowlist": settings.DEMO_EMAIL_ALLOWLIST,
            },
            "sms_provider": {
                "type": settings.SMS_PROVIDER_TYPE,
                "is_simulated": isinstance(sms_prov, MockSMSProvider),
                "health": sms_prov.check_health(),
            },
            "settings": {
                "max_retries": settings.NOTIFICATION_MAX_RETRIES,
                "retry_backoff_seconds": settings.NOTIFICATION_RETRY_BACKOFF_SECONDS,
            },
        }


notification_service = NotificationService()
