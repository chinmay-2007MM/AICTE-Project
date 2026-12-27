from datetime import datetime, timezone
from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.bank_adapter import (
    BankVerificationMode,
    BankVerificationOutcome,
    BankVerificationPayload,
    BankVerificationResult,
    get_bank_provider,
)
from app.core.config import get_settings
from app.models.fdr import FDRInstrument, SourceVerificationStatus
from app.models.user import User
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck
from app.services.audit_service import record_audit_event

logger = logging.getLogger("aicte-fdr-portal.bank-service")
settings = get_settings()

SUPPORTED_SCHEDULED_BANKS: List[str] = [
    "State Bank of India",
    "Punjab National Bank",
    "Canara Bank",
    "Bank of Baroda",
    "HDFC Bank",
    "ICICI Bank",
    "Axis Bank",
    "Union Bank of India",
    "Bank of India",
    "Central Bank of India",
    "Indian Bank",
    "Kotak Mahindra Bank",
    "IndusInd Bank",
    "Federal Bank",
    "Yes Bank",
    "IDBI Bank",
]

INTEGRATION_PREREQUISITES: List[str] = [
    "Formal MoU / Data-Exchange Agreement with partner Scheduled Commercial Bank or RBI Account Aggregator framework.",
    "Authorized Core Banking System (CBS) API endpoint (REST/SOAP) over secure leased line or mutual-TLS VPN.",
    "Provisioned Sandbox credentials (CLIENT_ID, CLIENT_SECRET, or X-API-KEY) with dedicated test instrument numbers.",
    "Webhooks or polling endpoints for asynchronous lien-marking and encumbrance verification callbacks.",
    "Dual-control approval policy before any external bank discharge or liquidation message is triggered.",
]


class BankVerificationService:
    """
    Service orchestrating banking verification checks, idempotency, and workflow guardrails.

    Core Invariants:
    1. Zero False Confirmations: An unavailable or failed verification is NEVER marked as verified.
    2. Simulated Transparency: Mock/simulator outcomes are explicitly labeled SIMULATED and never set SOURCE_CONFIRMED.
    3. Idempotent State: Repeated verification requests do not duplicate open discrepancies or corrupt instrument state.
    4. Row-Level Race Protection: Evaluates verification under database row lock (with_for_update).
    5. Clean Audit Trail: Logs sanitized provider provenance without leaking secret credentials.
    """

    def execute_verification(
        self,
        db: Session,
        fdr: FDRInstrument,
        actor: User,
        scenario: Optional[str] = None,
        provider_override: Optional[str] = None,
    ) -> BankVerificationResult:
        """
        Executes a bank verification check against the target instrument with row-level concurrency protection.
        """
        # 1. Acquire row lock to prevent race conditions during concurrent verification requests
        locked_fdr = db.execute(
            select(FDRInstrument).where(FDRInstrument.id == fdr.id).with_for_update()
        ).scalars().first()
        if not locked_fdr:
            locked_fdr = fdr

        # 2. Select appropriate provider (Simulated, Sandbox, or HTTP Gateway)
        provider = get_bank_provider(provider_type=provider_override)

        req_id = f"BNK-{uuid.uuid4().hex[:12].upper()}"
        payload = BankVerificationPayload(
            fdr_id=locked_fdr.id,
            bank_name=locked_fdr.bank_name,
            fdr_number=locked_fdr.fdr_number,
            principal_amount=locked_fdr.principal_amount,
            issue_date=locked_fdr.issue_date.isoformat() if hasattr(locked_fdr.issue_date, "isoformat") else str(locked_fdr.issue_date),
            maturity_date=locked_fdr.maturity_date.isoformat() if hasattr(locked_fdr.maturity_date, "isoformat") else str(locked_fdr.maturity_date),
            beneficiary_name=locked_fdr.beneficiary_name,
            request_id=req_id,
            ifsc_code=getattr(locked_fdr, "ifsc_code", None),
        )

        # 3. Dispatch to provider
        result = provider.verify(payload=payload, scenario=scenario)

        # 4. Strict Financial Guardrails & State Transitions
        if result.is_confirmed and result.mode != BankVerificationMode.SIMULATED:
            # Genuine confirmation from an authorized sandbox or live gateway
            locked_fdr.source_verification_status = SourceVerificationStatus.SOURCE_CONFIRMED
        elif result.outcome == BankVerificationOutcome.CONFIRMED:
            # Simulated match: explicitly flagged as simulated
            locked_fdr.source_verification_status = SourceVerificationStatus.SIMULATED_MATCH
        elif result.outcome in (BankVerificationOutcome.MISMATCH, BankVerificationOutcome.EXPIRED):
            locked_fdr.source_verification_status = SourceVerificationStatus.SIMULATED_MISMATCH
            # Idempotently upsert discrepancies
            self._upsert_discrepancy(
                db=db,
                fdr_id=locked_fdr.id,
                result=result,
                fdr=locked_fdr,
            )
        else:
            # UNAVAILABLE, TIMEOUT, RATE_LIMITED, SCHEMA_ERROR, UNAUTHORIZED, NOT_FOUND
            # CRITICAL RULE: An unavailable bank is NEVER a verified bank!
            locked_fdr.source_verification_status = SourceVerificationStatus.SOURCE_UNAVAILABLE

        # 4b. Evaluate active OPA dynamic policy rules for BANK_VERIFICATION
        try:
            from app.models.policy import PolicyCategory
            from app.services.policy_service import policy_service

            opa_input = {
                "fdr_number": locked_fdr.fdr_number,
                "bank_name": locked_fdr.bank_name,
                "principal_amount": float(locked_fdr.principal_amount),
                "provider": result.provider,
                "mode": result.mode.value,
                "outcome": result.outcome.value,
                "status_code": result.status_code,
                "is_confirmed": result.is_confirmed,
                "discrepancies_count": len(result.discrepancy_fields),
                "discrepancy_fields": result.discrepancy_fields,
                "lien_marked_to_aicte": result.sanitized_summary.get("lien_marked_to_aicte", False),
                "actor_role": actor.role if actor else None,
            }
            opa_eval = policy_service.evaluate_workflow_policy(
                category=PolicyCategory.BANK_VERIFICATION,
                action="verify_fdr",
                input_data=opa_input,
                db=db,
                actor=actor,
                target_type="fdr_instrument",
                target_id=str(locked_fdr.id),
                institution_id=locked_fdr.institution_id,
            )
            result.sanitized_summary["opa_evaluation"] = {
                "allowed": opa_eval.get("allowed", True),
                "decision": opa_eval.get("decision", "allow"),
                "reason_codes": opa_eval.get("reason_codes", []),
                "matched_rules": opa_eval.get("matched_rules", []),
            }
        except Exception as e:
            logger.warning("OPA policy evaluation in bank verification: %s", e)

        # 5. Persist VerificationCheck Entity Idempotently
        existing_check = db.execute(
            select(VerificationCheck).where(
                VerificationCheck.fdr_id == locked_fdr.id,
                VerificationCheck.request_id == result.request_id,
            )
        ).scalars().first()

        if not existing_check:
            check = VerificationCheck(
                id=uuid.uuid4(),
                fdr_id=locked_fdr.id,
                provider=result.provider,
                mode=result.mode.value,
                request_id=result.request_id,
                result=result.result_code,
                response_summary=result.sanitized_summary,
                checked_by=actor.id,
                checked_at=result.checked_at,
            )
            db.add(check)

        # 6. Append Tamper-Evident Audit Event
        record_audit_event(
            db=db,
            action="BANK_VERIFICATION_CHECK_EXECUTED",
            target_type="fdr_instrument",
            target_id=str(locked_fdr.id),
            actor=actor,
            event_metadata={
                "request_id": result.request_id,
                "provider": result.provider,
                "mode": result.mode.value,
                "result": result.result_code,
                "outcome": result.outcome.value,
                "is_confirmed": result.is_confirmed,
                "status_code": result.status_code,
                "error_code": result.error_code,
                "discrepancies": result.discrepancy_fields,
            },
        )

        return result

    def _upsert_discrepancy(
        self,
        db: Session,
        fdr_id: uuid.UUID,
        result: BankVerificationResult,
        fdr: FDRInstrument,
    ) -> List[Discrepancy]:
        """Idempotently records or updates OPEN discrepancies for mismatch or expired instruments."""
        created_discs: List[Discrepancy] = []

        fields_to_record = result.discrepancy_fields or (
            ["principal_amount"] if result.outcome == BankVerificationOutcome.MISMATCH else ["lifecycle_status"]
        )

        for field_name in fields_to_record:
            if field_name == "principal_amount":
                sub_val = str(fdr.principal_amount)
                ext_val = str(result.sanitized_summary.get("cbs_recorded_principal", "0.00"))
            elif field_name == "maturity_date":
                sub_val = str(fdr.maturity_date)
                ext_val = str(result.sanitized_summary.get("cbs_recorded_maturity_date", "N/A"))
            elif field_name == "issue_date":
                sub_val = str(fdr.issue_date)
                ext_val = str(result.sanitized_summary.get("cbs_recorded_issue_date", "N/A"))
            elif field_name == "beneficiary_name":
                sub_val = str(fdr.beneficiary_name)
                ext_val = str(result.sanitized_summary.get("cbs_recorded_beneficiary", "N/A"))
            elif field_name in ("ifsc_code", "fdr_number"):
                sub_val = str(getattr(fdr, field_name, "N/A"))
                ext_val = str(result.sanitized_summary.get(f"cbs_recorded_{field_name}", "N/A"))
            elif field_name == "lien_status":
                sub_val = "AICTE Lien Required"
                ext_val = "Lien NOT Marked"
            else:  # lifecycle_status / expired
                sub_val = fdr.status.value
                ext_val = "LIQUIDATED_AT_BANK"

            existing = db.execute(
                select(Discrepancy).where(
                    Discrepancy.fdr_id == fdr_id,
                    Discrepancy.field_name == field_name,
                    Discrepancy.status == DiscrepancyStatus.OPEN,
                )
            ).scalars().first()

            if existing:
                existing.submitted_value = sub_val
                existing.extracted_value = ext_val
                created_discs.append(existing)
            else:
                disc = Discrepancy(
                    id=uuid.uuid4(),
                    fdr_id=fdr_id,
                    field_name=field_name,
                    submitted_value=sub_val,
                    extracted_value=ext_val,
                    severity="CRITICAL",
                    status=DiscrepancyStatus.OPEN,
                    resolution_note=None,
                )
                db.add(disc)
                created_discs.append(disc)

        return created_discs

    def get_provider_status(self) -> Dict[str, Any]:
        """Returns diagnostic status of the bank verification adapter and integration readiness."""
        provider = get_bank_provider()
        health = provider.check_health()
        is_live = getattr(provider, "mode", None) == BankVerificationMode.PRODUCTION
        is_sandbox = getattr(provider, "mode", None) == BankVerificationMode.SANDBOX

        # Probe Stoplight Prism mock service health
        prism_provider = get_bank_provider("PRISM")
        prism_health = prism_provider.check_health()

        return {
            "provider_type": settings.BANK_PROVIDER_TYPE,
            "mode": getattr(provider, "mode", BankVerificationMode.SIMULATED).value,
            "status": health.get("status", "UNKNOWN"),
            "is_live": is_live,
            "sandbox_available": is_sandbox or bool(settings.BANK_API_BASE_URL),
            "prism_service": {
                "status": prism_health.get("status", "DOWN"),
                "mock_url": getattr(prism_provider, "mock_url", settings.PRISM_MOCK_URL),
                "spec_file": settings.OPENAPI_SPEC_PATH,
                "mode": "SIMULATED",
                "details": prism_health.get("details", {}),
            },
            "supported_banks": SUPPORTED_SCHEDULED_BANKS,
            "integration_prerequisites": INTEGRATION_PREREQUISITES,
            "details": health,
        }


bank_verification_service = BankVerificationService()
