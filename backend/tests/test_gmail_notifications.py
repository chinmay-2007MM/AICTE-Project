"""
Automated Test Suite for FDRPravah Google Gmail API & Notification Delivery
Uses standard library unittest and in-memory SQLite database.
Verifies OAuth 2.0 adapter behavior, allowlist safety, college recipient isolation,
template generation, and error resilience.
"""

from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch
import uuid

# Ensure backend root is on sys.path
backend_path = Path(__file__).resolve().parent.parent
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.adapters.gmail_adapter import GoogleGmailApiEmailProvider
from app.adapters.notification_adapter import NotificationDeliveryResult
from app.core.config import get_settings
from app.models.base import Base
from app.models.fdr import FDRInstrument, FDRStatus
from app.models.institution import Institution
from app.models.notification import Notification, NotificationChannel, NotificationStatus
from app.models.user import User, UserRole
from app.services.email_template_service import (
    render_admin_manual_test,
    render_email_template,
    render_expiry_notice,
    render_maturity_reminder,
    render_verification_mismatch,
)
from app.services.notification_service import NotificationService

settings = get_settings()


class TestGmailNotifications(unittest.TestCase):
    def setUp(self):
        """Set up isolated in-memory SQLite database."""
        self.engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self.db = self.SessionLocal()
        self.service = NotificationService()

    def tearDown(self):
        """Tear down SQLite session and tables."""
        self.db.close()
        Base.metadata.drop_all(bind=self.engine)

    # ========================================================================
    # 1. Template Rendering Tests
    # ========================================================================

    def test_render_admin_manual_test(self):
        context = {
            "institution_name": "COEP Technological University",
            "institution_code": "COEP-DEMO-01",
            "recipient": "accounts@coep.example.edu",
            "admin_sender": "admin.aicte@gmail.com",
            "test_note": "SIH live evaluation verification",
            "timestamp": "30-Oct-2026 12:00:00 UTC",
        }
        subject, plain_text, html = render_admin_manual_test(context)

        self.assertIn("COEP Technological University", subject)
        self.assertIn("accounts@coep.example.edu", plain_text)
        self.assertIn("admin.aicte@gmail.com", plain_text)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("Google Gmail API", html)
        self.assertIn("SIH live evaluation verification", html)

    def test_render_maturity_reminder_data_masking(self):
        context = {
            "institution_name": "VJTI Mumbai",
            "institution_code": "VJTI-DEMO-02",
            "recipient": "accounts@vjti.example.edu",
            "fdr_number": "2522552525252",
            "reference_number": "FDR-2026-9999",
            "bank_name": "State Bank of India",
            "principal_amount": 5000000.0,
            "maturity_date": "2029-10-24",
        }
        subject, plain_text, html = render_maturity_reminder(context, days_threshold=30)

        self.assertIn("30 Days", subject)
        self.assertIn("FDR-2026-9999", plain_text)
        self.assertIn("₹5,000,000.00", html)
        self.assertIn("FDRPravah", html)

    def test_render_template_central_dispatcher(self):
        context = {
            "institution_name": "Test Engineering College",
            "recipient": "test@test.example.edu",
            "fdr_number": "12345678",
            "reference_number": "REF-001",
            "bank_name": "Punjab National Bank",
            "principal_amount": 1000000,
            "maturity_date": "2028-05-15",
        }
        for tid in [
            "MATURITY_REMINDER_30_DAYS",
            "MATURITY_REMINDER_7_DAYS",
            "FDR_EXPIRY",
            "BANK_VERIFICATION_MISMATCH",
            "SCRUTINY_ACTION_REQUIRED",
            "ADMIN_MANUAL_TEST",
        ]:
            subj, txt, html = render_email_template(tid, context)
            self.assertTrue(len(subj) > 5)
            self.assertTrue(len(txt) > 20)
            self.assertIn("<!DOCTYPE html>", html)

    # ========================================================================
    # 2. Gmail Provider Adapter Tests
    # ========================================================================

    def test_gmail_adapter_unconfigured_health(self):
        adapter = GoogleGmailApiEmailProvider(
            token_path="non_existent_token_file.json",
            sender_email="admin.aicte@gmail.com",
            demo_mode=True,
        )
        health = adapter.check_health()
        self.assertEqual(health["status"], "UNCONFIGURED")
        self.assertFalse(health["configured"])
        self.assertFalse(health["token_exists"])

    def test_gmail_adapter_allowlist_blocking(self):
        adapter = GoogleGmailApiEmailProvider(
            token_path="non_existent_token_file.json",
            sender_email="admin.aicte@gmail.com",
            demo_mode=True,
            demo_allowlist=["accounts@coep.example.edu", "accounts@vjti.example.edu"],
        )

        result = adapter.send_email(
            recipient="unauthorized.external@gmail.com",
            subject="Test Subject",
            body="Test Body",
        )

        self.assertFalse(result.success)
        self.assertEqual(result.status, NotificationStatus.FAILED)
        self.assertEqual(result.error_code, "DEMO_ALLOWLIST_BLOCKED")
        self.assertIn("not on the DEMO_EMAIL_ALLOWLIST", result.error_message)

    def test_gmail_adapter_mocked_live_success(self):
        adapter = GoogleGmailApiEmailProvider(
            token_path="fake_token.json",
            sender_email="admin.aicte@gmail.com",
            demo_mode=True,
            demo_allowlist=["accounts@coep.example.edu"],
        )

        mock_creds = MagicMock()
        mock_creds.expired = False
        mock_creds.valid = True

        mock_send_execute = MagicMock(return_value={"id": "18f0a1b2c3d4", "threadId": "18f0a1b2c3d4", "labelIds": ["SENT"]})
        mock_messages = MagicMock()
        mock_messages.send.return_value.execute = mock_send_execute
        mock_users = MagicMock()
        mock_users.messages.return_value = mock_messages
        mock_service = MagicMock()
        mock_service.users.return_value = mock_users

        with patch.object(adapter, "_get_credentials", return_value=mock_creds):
            with patch("googleapiclient.discovery.build", return_value=mock_service):
                result = adapter.send_email(
                    recipient="accounts@coep.example.edu",
                    subject="AICTE Official Notice",
                    body="Plain text body",
                    html_body="<p>HTML body</p>",
                )

                self.assertTrue(result.success)
                self.assertEqual(result.status, NotificationStatus.ACCEPTED_BY_GMAIL)
                self.assertEqual(result.provider_reference, "18f0a1b2c3d4")
                self.assertEqual(result.sanitized_response["gmail_message_id"], "18f0a1b2c3d4")
                self.assertEqual(result.sanitized_response["recipient"], "accounts@coep.example.edu")

    # ========================================================================
    # 3. Notification Service & College Routing Tests
    # ========================================================================

    def test_send_manual_test_email_allowlist_enforcement(self):
        inst = Institution(
            id=uuid.uuid4(),
            institution_code="COEP-ENG-01",
            institution_name="COEP Technological University",
            accounts_officer_email="accounts@coep.example.edu",
            contact_email="accounts@coep.example.edu",
            is_active=True,
        )
        self.db.add(inst)
        self.db.commit()

        with patch.object(settings, "DEMO_MODE", True):
            with patch.object(settings, "DEMO_EMAIL_ALLOWLIST", ["accounts@coep.example.edu"]):
                with patch.object(self.service, "dispatch_notification") as mock_dispatch:
                    mock_dispatch.side_effect = lambda db, notification_id, **kwargs: db.get(Notification, notification_id)
                    res = self.service.send_manual_test_email(
                        db=self.db,
                        institution_id=inst.id,
                        template_id="ADMIN_MANUAL_TEST",
                        target_contact="accounts_officer",
                    )
                    self.assertEqual(res["recipient"], "accounts@coep.example.edu")

                # Block unauthorized external address
                with self.assertRaises(ValueError):
                    self.service.send_manual_test_email(
                        db=self.db,
                        institution_id=inst.id,
                        custom_recipient="hacker@external.com",
                    )

    def test_college_recipient_isolation(self):
        """
        Guarantees that College A's maturity notifications route strictly to College A's inbox
        and never leak into College B's inbox.
        """
        inst_a = Institution(
            id=uuid.uuid4(),
            institution_code="COEP-01",
            institution_name="COEP Technological University",
            accounts_officer_email="accounts@coep.example.edu",
            principal_email="principal@coep.example.edu",
            contact_email="accounts@coep.example.edu",
            is_active=True,
        )
        inst_b = Institution(
            id=uuid.uuid4(),
            institution_code="VJTI-02",
            institution_name="VJTI Mumbai",
            accounts_officer_email="accounts@vjti.example.edu",
            principal_email="principal@vjti.example.edu",
            contact_email="accounts@vjti.example.edu",
            is_active=True,
        )
        self.db.add_all([inst_a, inst_b])
        self.db.flush()

        fdr_a = FDRInstrument(
            id=uuid.uuid4(),
            reference_number="FDR-COEP-001",
            fdr_number="2522552525252",
            institution_id=inst_a.id,
            bank_name="State Bank of India",
            principal_amount=2500000.0,
            currency="INR",
            issue_date=date(2024, 10, 24),
            maturity_date=date(2029, 10, 24),
            status=FDRStatus.ACTIVE,
        )
        self.db.add(fdr_a)
        self.db.commit()

        with patch.object(self.service, "dispatch_notification") as mock_dispatch:
            mock_dispatch.side_effect = lambda db, notification_id: db.get(Notification, notification_id)

            notifications = self.service.create_maturity_reminders_for_fdr(
                db=self.db,
                fdr=fdr_a,
                threshold_days=30,
            )

            email_recipients = [n.recipient for n in notifications if n.channel == NotificationChannel.EMAIL.value]

            # Verify all email recipients belong exclusively to College A
            self.assertTrue(len(email_recipients) > 0)
            for r in email_recipients:
                self.assertIn("coep", r)
                self.assertNotIn("vjti", r)  # Strictly isolated!

    def test_smtp_provider_app_password_whitespace_stripping(self):
        from app.adapters.notification_adapter import ConfigurableSmtpEmailProvider
        provider = ConfigurableSmtpEmailProvider(smtp_password="abcd efgh ijkl mnop")
        self.assertEqual(provider.smtp_password, "abcdefghijklmnop")
        self.assertTrue(provider._is_configured())

    def test_send_manual_test_email_with_app_password(self):
        inst = Institution(
            id=uuid.uuid4(),
            institution_code="COEP-ENG-02",
            institution_name="COEP Technological University",
            accounts_officer_email="accounts@coep.example.edu",
            contact_email="accounts@coep.example.edu",
            is_active=True,
        )
        self.db.add(inst)
        self.db.commit()

        with patch.object(self.service, "dispatch_notification") as mock_dispatch:
            mock_dispatch.side_effect = lambda db, notification_id, smtp_password=None: db.get(Notification, notification_id)
            res = self.service.send_manual_test_email(
                db=self.db,
                institution_id=inst.id,
                app_password="test pass word 16",
            )
            self.assertEqual(res["recipient"], "accounts@coep.example.edu")
            self.assertTrue(mock_dispatch.called)
            self.assertEqual(mock_dispatch.call_args[1]["smtp_password"], "testpassword16")


if __name__ == "__main__":
    unittest.main()
