from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal
import enum
import logging
import re
from typing import Any, Dict, List, Optional, Union
import uuid
import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.fdr import FDRInstrument, SourceVerificationStatus
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck

logger = logging.getLogger("aicte-fdr-portal.bank-adapter")
settings = get_settings()


class BankVerificationMode(str, enum.Enum):
    """Execution mode of the bank verification provider."""
    SIMULATED = "SIMULATED"
    SANDBOX = "SANDBOX"
    PRODUCTION = "PRODUCTION"


class BankVerificationOutcome(str, enum.Enum):
    """Standardized outcome classification for bank verification."""
    CONFIRMED = "CONFIRMED"
    MISMATCH = "MISMATCH"
    EXPIRED = "EXPIRED"
    UNAVAILABLE = "UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    UNAUTHORIZED = "UNAUTHORIZED"
    SCHEMA_ERROR = "SCHEMA_ERROR"
    NOT_FOUND = "NOT_FOUND"


class BankVerificationPayload(BaseModel):
    """Standardized verification request payload dispatched to banking providers."""
    fdr_id: uuid.UUID
    bank_name: str
    fdr_number: str
    principal_amount: Decimal
    issue_date: str
    maturity_date: str
    beneficiary_name: str
    request_id: str
    ifsc_code: Optional[str] = None
    account_number: Optional[str] = None


class BankVerificationResult(BaseModel):
    """Standardized response schema returned by all bank verification providers."""
    request_id: str
    provider: str
    mode: BankVerificationMode
    banner: Optional[str] = None
    outcome: BankVerificationOutcome
    result_code: str
    status_code: int = 200
    is_confirmed: bool = False
    cbs_reference_id: Optional[str] = None
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    field_comparisons: List[Dict[str, Any]] = Field(default_factory=list)
    discrepancy_fields: List[str] = Field(default_factory=list)
    unsupported_fields: List[str] = Field(default_factory=list)
    sanitized_summary: Dict[str, Any] = Field(default_factory=dict)


def compare_fdr_with_bank_response(
    payload: BankVerificationPayload,
    bank_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Unified field-by-field comparison logic shared across Prism mock, sandbox,
    and production banking gateway providers.
    
    Compares:
    - FDR Number (normalized case & whitespace)
    - Bank Name (case-insensitive substring/normalized)
    - Principal Amount (numeric equality with Decimal precision)
    - Issue Date (ISO date comparison)
    - Maturity Date (ISO date comparison)
    - Beneficiary Name (normalized pledgee comparison)
    - IFSC Code (if present in bank response)
    - Lien Status (verifies lien_marked_to_aicte == True)
    """
    comparisons: List[Dict[str, Any]] = []
    discrepancies: List[str] = []
    unsupported: List[str] = list(bank_data.get("unsupported_fields") or [])

    # 1. FDR Number
    cbs_fdr = str(bank_data.get("fdr_number") or bank_data.get("cbs_recorded_fdr_number") or "").strip()
    sub_fdr = str(payload.fdr_number).strip()
    if cbs_fdr and cbs_fdr.upper() == sub_fdr.upper():
        comparisons.append({
            "field": "fdr_number",
            "submitted_value": sub_fdr,
            "bank_value": cbs_fdr,
            "status": "MATCH",
            "message": "FDR instrument number matches CBS record.",
        })
    elif cbs_fdr:
        discrepancies.append("fdr_number")
        comparisons.append({
            "field": "fdr_number",
            "submitted_value": sub_fdr,
            "bank_value": cbs_fdr,
            "status": "MISMATCH",
            "message": f"FDR number mismatch: submitted '{sub_fdr}' vs CBS '{cbs_fdr}'.",
        })

    # 2. Bank Name
    cbs_bank = str(bank_data.get("bank_name") or "").strip()
    sub_bank = str(payload.bank_name).strip()
    if cbs_bank and (sub_bank.lower() in cbs_bank.lower() or cbs_bank.lower() in sub_bank.lower()):
        comparisons.append({
            "field": "bank_name",
            "submitted_value": sub_bank,
            "bank_value": cbs_bank,
            "status": "MATCH",
            "message": "Issuing bank confirmed.",
        })
    elif cbs_bank:
        discrepancies.append("bank_name")
        comparisons.append({
            "field": "bank_name",
            "submitted_value": sub_bank,
            "bank_value": cbs_bank,
            "status": "MISMATCH",
            "message": f"Issuing bank mismatch: submitted '{sub_bank}' vs CBS '{cbs_bank}'.",
        })

    # 3. Principal Amount
    cbs_amt_raw = bank_data.get("cbs_recorded_principal")
    if cbs_amt_raw is not None:
        try:
            cbs_amt = Decimal(str(cbs_amt_raw))
            sub_amt = Decimal(str(payload.principal_amount))
            if cbs_amt == sub_amt:
                comparisons.append({
                    "field": "principal_amount",
                    "submitted_value": str(sub_amt),
                    "bank_value": str(cbs_amt),
                    "status": "MATCH",
                    "message": f"Principal amount matches (₹{sub_amt:,.2f}).",
                })
            else:
                discrepancies.append("principal_amount")
                comparisons.append({
                    "field": "principal_amount",
                    "submitted_value": str(sub_amt),
                    "bank_value": str(cbs_amt),
                    "status": "MISMATCH",
                    "message": f"Principal amount mismatch: submitted ₹{sub_amt:,.2f} vs CBS ₹{cbs_amt:,.2f}.",
                })
        except Exception:
            discrepancies.append("principal_amount")
            comparisons.append({
                "field": "principal_amount",
                "submitted_value": str(payload.principal_amount),
                "bank_value": str(cbs_amt_raw),
                "status": "MISMATCH",
                "message": "Unparseable CBS principal amount.",
            })

    # 4. Issue Date
    cbs_issue = str(bank_data.get("cbs_recorded_issue_date") or bank_data.get("issue_date") or "").strip()
    sub_issue = str(payload.issue_date).strip()
    if cbs_issue and cbs_issue == sub_issue:
        comparisons.append({
            "field": "issue_date",
            "submitted_value": sub_issue,
            "bank_value": cbs_issue,
            "status": "MATCH",
            "message": "Deposit issue date matches.",
        })
    elif cbs_issue:
        discrepancies.append("issue_date")
        comparisons.append({
            "field": "issue_date",
            "submitted_value": sub_issue,
            "bank_value": cbs_issue,
            "status": "MISMATCH",
            "message": f"Issue date mismatch: submitted {sub_issue} vs CBS {cbs_issue}.",
        })

    # 5. Maturity Date
    cbs_mat = str(bank_data.get("cbs_recorded_maturity_date") or bank_data.get("maturity_date") or "").strip()
    sub_mat = str(payload.maturity_date).strip()
    if cbs_mat and cbs_mat == sub_mat:
        comparisons.append({
            "field": "maturity_date",
            "submitted_value": sub_mat,
            "bank_value": cbs_mat,
            "status": "MATCH",
            "message": "Deposit maturity date matches.",
        })
    elif cbs_mat:
        discrepancies.append("maturity_date")
        comparisons.append({
            "field": "maturity_date",
            "submitted_value": sub_mat,
            "bank_value": cbs_mat,
            "status": "MISMATCH",
            "message": f"Maturity date mismatch: submitted {sub_mat} vs CBS {cbs_mat}.",
        })

    # 6. Beneficiary Name
    cbs_bene = str(bank_data.get("cbs_recorded_beneficiary") or bank_data.get("beneficiary_name") or "").strip()
    sub_bene = str(payload.beneficiary_name).strip()
    if cbs_bene and (sub_bene.lower() in cbs_bene.lower() or cbs_bene.lower() in sub_bene.lower()):
        comparisons.append({
            "field": "beneficiary_name",
            "submitted_value": sub_bene,
            "bank_value": cbs_bene,
            "status": "MATCH",
            "message": "Beneficiary pledge matches AICTE entity.",
        })
    elif cbs_bene:
        discrepancies.append("beneficiary_name")
        comparisons.append({
            "field": "beneficiary_name",
            "submitted_value": sub_bene,
            "bank_value": cbs_bene,
            "status": "MISMATCH",
            "message": f"Beneficiary mismatch: submitted '{sub_bene}' vs CBS '{cbs_bene}'.",
        })

    # 7. IFSC Code (if present in bank response)
    cbs_ifsc = str(bank_data.get("cbs_recorded_ifsc") or bank_data.get("ifsc_code") or "").strip()
    sub_ifsc = str(payload.ifsc_code or "").strip()
    if cbs_ifsc:
        if sub_ifsc and cbs_ifsc.upper() == sub_ifsc.upper():
            comparisons.append({
                "field": "ifsc_code",
                "submitted_value": sub_ifsc,
                "bank_value": cbs_ifsc,
                "status": "MATCH",
                "message": "Branch IFSC code confirmed.",
            })
        elif sub_ifsc:
            discrepancies.append("ifsc_code")
            comparisons.append({
                "field": "ifsc_code",
                "submitted_value": sub_ifsc,
                "bank_value": cbs_ifsc,
                "status": "MISMATCH",
                "message": f"IFSC mismatch: submitted '{sub_ifsc}' vs CBS '{cbs_ifsc}'.",
            })
        else:
            comparisons.append({
                "field": "ifsc_code",
                "submitted_value": "N/A",
                "bank_value": cbs_ifsc,
                "status": "MATCH",
                "message": f"CBS reports branch IFSC {cbs_ifsc}.",
            })

    # 8. Lien Status
    lien_val = bank_data.get("lien_marked_to_aicte")
    if lien_val is True:
        comparisons.append({
            "field": "lien_status",
            "submitted_value": "AICTE Lien Required",
            "bank_value": "Lien Marked to AICTE",
            "status": "MATCH",
            "message": "Encumbrance/lien confirmed in favor of AICTE.",
        })
    elif lien_val is False:
        discrepancies.append("lien_status")
        comparisons.append({
            "field": "lien_status",
            "submitted_value": "AICTE Lien Required",
            "bank_value": "Lien NOT Marked",
            "status": "MISMATCH",
            "message": "Lien is NOT marked in favor of AICTE in bank records.",
        })
    else:
        unsupported.append("lien_status")
        comparisons.append({
            "field": "lien_status",
            "submitted_value": "AICTE Lien Required",
            "bank_value": "Unsupported by Provider",
            "status": "UNSUPPORTED",
            "message": "Lien status verification unsupported by this provider gateway.",
        })

    # 9. Unsupported secondary fields
    for unf in unsupported:
        if unf not in [c["field"] for c in comparisons]:
            comparisons.append({
                "field": unf,
                "submitted_value": "Extracted",
                "bank_value": "Unsupported",
                "status": "UNSUPPORTED",
                "message": f"Field '{unf}' is unsupported by the current banking gateway contract.",
            })

    return {
        "is_match": len(discrepancies) == 0,
        "discrepancies": discrepancies,
        "unsupported_fields": unsupported,
        "field_comparisons": comparisons,
    }


class BaseBankVerificationProvider(ABC):
    """Abstract contract for all banking verification providers (mock, sandbox, and production)."""

    @abstractmethod
    def verify(
        self,
        payload: BankVerificationPayload,
        scenario: Optional[str] = None,
    ) -> BankVerificationResult:
        """Executes verification check and returns standardized outcome."""
        pass

    @abstractmethod
    def check_health(self) -> Dict[str, Any]:
        """Probes provider gateway availability without mutating records."""
        pass


class SimulatedBankProvider(BaseBankVerificationProvider):
    """
    Deterministic mock provider generating synthetic bank outcomes.
    All outputs explicitly carry the SIMULATION_BANNER disclaimer.
    """

    SIMULATION_BANNER = "SIMULATED BANK API — SYNTHETIC DATA"

    def verify(
        self,
        payload: BankVerificationPayload,
        scenario: Optional[str] = "MATCH",
    ) -> BankVerificationResult:
        scenario_upper = (scenario or "MATCH").upper().strip()
        checked_at = datetime.now(timezone.utc)
        req_id = payload.request_id

        if scenario_upper == "MATCH":
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "CONFIRMED",
                "bank_name": payload.bank_name,
                "fdr_number": payload.fdr_number,
                "verified_principal": str(payload.principal_amount),
                "verified_maturity_date": payload.maturity_date,
                "verified_beneficiary": payload.beneficiary_name,
                "lien_marked_to_aicte": True,
                "message": "Instrument details successfully confirmed against simulated CBS registry.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.CONFIRMED,
                result_code="MATCH_SIMULATED",
                status_code=200,
                is_confirmed=False,  # Simulation NEVER counts as legal bank confirmation!
                cbs_reference_id=f"CBS-SIM-{req_id[-8:]}",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        elif scenario_upper == "MISMATCH":
            mismatched_amount = (
                payload.principal_amount - Decimal("100000.00")
                if payload.principal_amount > 100000
                else payload.principal_amount + Decimal("50000.00")
            )
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "DISCREPANCY_DETECTED",
                "bank_name": payload.bank_name,
                "fdr_number": payload.fdr_number,
                "cbs_recorded_principal": str(mismatched_amount),
                "submitted_principal": str(payload.principal_amount),
                "message": f"CBS balance mismatch: Bank reports ₹{mismatched_amount} vs submitted ₹{payload.principal_amount}.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.MISMATCH,
                result_code="MISMATCH_SIMULATED",
                status_code=200,
                is_confirmed=False,
                cbs_reference_id=f"CBS-SIM-{req_id[-8:]}",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        elif scenario_upper == "EXPIRED":
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "EXPIRED",
                "bank_name": payload.bank_name,
                "fdr_number": payload.fdr_number,
                "message": "Bank reports the fixed deposit has matured and was liquidated or transferred.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.EXPIRED,
                result_code="EXPIRED_SIMULATED",
                status_code=200,
                is_confirmed=False,
                cbs_reference_id=f"CBS-SIM-{req_id[-8:]}",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        elif scenario_upper in ("UNAVAILABLE", "SERVICE_UNAVAILABLE"):
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "TIMEOUT",
                "message": "Simulated bank gateway timed out after 30000ms. Safe retry available.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.UNAVAILABLE,
                result_code="SERVICE_UNAVAILABLE_SIMULATED",
                status_code=503,
                is_confirmed=False,
                error_code="GATEWAY_UNAVAILABLE",
                error_message="Simulated bank CBS endpoint unavailable.",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        elif scenario_upper == "TIMEOUT":
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "GATEWAY_TIMEOUT",
                "message": "Gateway timed out waiting for core banking response.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.TIMEOUT,
                result_code="TIMEOUT_SIMULATED",
                status_code=504,
                is_confirmed=False,
                error_code="GATEWAY_TIMEOUT",
                error_message="Simulated gateway socket timeout.",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        elif scenario_upper == "RATE_LIMITED":
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "RATE_LIMITED",
                "message": "Simulated CBS quota exceeded: HTTP 429 Too Many Requests.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.RATE_LIMITED,
                result_code="RATE_LIMITED_SIMULATED",
                status_code=429,
                is_confirmed=False,
                error_code="RATE_LIMIT_EXCEEDED",
                error_message="Too many requests to bank verification endpoint.",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

        else:  # SCHEMA_ERROR or unrecognized
            summary = {
                "banner": self.SIMULATION_BANNER,
                "status": "SCHEMA_ERROR",
                "message": "Malformed payload returned by simulated endpoint; failed safely.",
            }
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.SCHEMA_ERROR,
                result_code="SCHEMA_ERROR_SIMULATED",
                status_code=502,
                is_confirmed=False,
                error_code="INVALID_PAYLOAD",
                error_message="Simulated response schema violation.",
                checked_at=checked_at,
                sanitized_summary=summary,
            )

    def check_health(self) -> Dict[str, Any]:
        return {
            "status": "UP",
            "provider": "Prism-Bank-API-Mock",
            "mode": "SIMULATED",
            "banner": self.SIMULATION_BANNER,
            "message": "Simulator operational for deterministic test scenarios.",
        }


class ConfigurableHttpBankProvider(BaseBankVerificationProvider):
    """
    Integration-ready HTTP/REST provider connector for banking gateways and official sandboxes.
    Operates in SANDBOX or PRODUCTION mode.
    
    Security & Reliability Controls:
    1. Enforces strict connection/read timeouts (default: 10s).
    2. Masks credentials, authorization tokens, and secrets from audit and summary logs.
    3. Handles 401/403 (auth), 429 (rate-limit), 500/503 (unavailable), and 504 (timeout) safely.
    4. Validates incoming payload shapes against contract schemas.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        timeout_seconds: Optional[int] = None,
        mode: BankVerificationMode = BankVerificationMode.SANDBOX,
    ):
        self.base_url = (base_url or settings.BANK_API_BASE_URL or "").strip()
        self.api_key = api_key or settings.BANK_API_KEY
        self.client_id = client_id or settings.BANK_API_CLIENT_ID
        self.client_secret = client_secret or settings.BANK_API_CLIENT_SECRET
        self.timeout_seconds = timeout_seconds or settings.BANK_API_TIMEOUT_SECONDS
        self.mode = mode

    def _is_configured(self) -> bool:
        return bool(self.base_url and (self.api_key or self.client_id))

    def verify(
        self,
        payload: BankVerificationPayload,
        scenario: Optional[str] = None,
    ) -> BankVerificationResult:
        checked_at = datetime.now(timezone.utc)
        req_id = payload.request_id

        # 1. Configuration check guard
        if not self._is_configured():
            return BankVerificationResult(
                request_id=req_id,
                provider="Http-Bank-Gateway",
                mode=self.mode,
                outcome=BankVerificationOutcome.UNAVAILABLE,
                result_code="BANK_GATEWAY_NOT_CONFIGURED",
                status_code=503,
                is_confirmed=False,
                error_code="PROVIDER_NOT_CONFIGURED",
                error_message=(
                    "Bank API Gateway base URL or credentials are not configured. "
                    "An authorized banking sandbox or live CBS connector must be provisioned."
                ),
                checked_at=checked_at,
                sanitized_summary={
                    "status": "UNCONFIGURED",
                    "provider": "Http-Bank-Gateway",
                    "requires": [
                        "Authorized Bank API endpoint (BANK_API_BASE_URL)",
                        "Client credentials / API Key (BANK_API_KEY or CLIENT_ID)",
                        "Valid mutual TLS certificate or signed token",
                    ],
                },
            )

        # 2. HTTP Request Execution
        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": req_id,
        }
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        if self.client_id:
            headers["X-Client-ID"] = self.client_id

        request_body = {
            "fdr_number": payload.fdr_number,
            "bank_name": payload.bank_name,
            "principal_amount": str(payload.principal_amount),
            "issue_date": payload.issue_date,
            "maturity_date": payload.maturity_date,
            "beneficiary_name": payload.beneficiary_name,
        }

        try:
            with httpx.Client(timeout=float(self.timeout_seconds)) as client:
                resp = client.post(
                    f"{self.base_url.rstrip('/')}/v1/fdr-verifications",
                    json=request_body,
                    headers=headers,
                )

                # Handle HTTP Status codes
                if resp.status_code == 429:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.RATE_LIMITED,
                        result_code="BANK_RATE_LIMIT_EXCEEDED",
                        status_code=429,
                        is_confirmed=False,
                        error_code="RATE_LIMIT_EXCEEDED",
                        error_message="Bank gateway throttled request (HTTP 429).",
                        checked_at=checked_at,
                        sanitized_summary={"status": "RATE_LIMITED", "retry_after": resp.headers.get("Retry-After", "60")},
                    )

                if resp.status_code in (401, 403):
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.UNAUTHORIZED,
                        result_code="BANK_AUTH_FAILED",
                        status_code=resp.status_code,
                        is_confirmed=False,
                        error_code="AUTHENTICATION_FAILED",
                        error_message="Bank gateway rejected API authentication credentials.",
                        checked_at=checked_at,
                        sanitized_summary={"status": "AUTH_FAILED", "http_status": resp.status_code},
                    )

                if resp.status_code >= 500:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.UNAVAILABLE,
                        result_code="BANK_GATEWAY_ERROR",
                        status_code=resp.status_code,
                        is_confirmed=False,
                        error_code="SERVER_ERROR",
                        error_message=f"Bank CBS responded with server error {resp.status_code}.",
                        checked_at=checked_at,
                        sanitized_summary={"status": "SERVER_ERROR", "http_status": resp.status_code},
                    )

                # Parse JSON payload safely
                try:
                    data = resp.json()
                except Exception:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.SCHEMA_ERROR,
                        result_code="MALFORMED_BANK_RESPONSE",
                        status_code=502,
                        is_confirmed=False,
                        error_code="SCHEMA_ERROR",
                        error_message="Bank gateway returned non-JSON or unparseable response.",
                        checked_at=checked_at,
                        sanitized_summary={"status": "MALFORMED_RESPONSE"},
                    )

                # Validate expected response structure
                outcome_str = str(data.get("outcome", data.get("result", ""))).upper()
                cbs_ref = data.get("cbs_reference_id") or data.get("reference_id")

                # Run unified field comparison
                comparison = compare_fdr_with_bank_response(payload, data)
                discrepancies = comparison["discrepancies"]
                field_comps = comparison["field_comparisons"]
                unsupported_fields = comparison["unsupported_fields"]

                if outcome_str in ("MATCH", "CONFIRMED", "VALID"):
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.CONFIRMED,
                        result_code="SOURCE_CONFIRMED",
                        status_code=200,
                        is_confirmed=True,
                        cbs_reference_id=str(cbs_ref) if cbs_ref else None,
                        checked_at=checked_at,
                        field_comparisons=field_comps,
                        discrepancy_fields=discrepancies,
                        unsupported_fields=unsupported_fields,
                        sanitized_summary={
                            "status": "SOURCE_CONFIRMED",
                            "cbs_reference_id": str(cbs_ref) if cbs_ref else None,
                            "bank_name": payload.bank_name,
                            "fdr_number": payload.fdr_number,
                            "field_comparisons": field_comps,
                            "discrepancy_fields": discrepancies,
                            "message": data.get("message", "Instrument confirmed by authorized bank gateway."),
                        },
                    )
                elif outcome_str in ("MISMATCH", "DISCREPANCY"):
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.MISMATCH,
                        result_code="MISMATCH",
                        status_code=200,
                        is_confirmed=False,
                        cbs_reference_id=str(cbs_ref) if cbs_ref else None,
                        checked_at=checked_at,
                        field_comparisons=field_comps,
                        discrepancy_fields=discrepancies,
                        unsupported_fields=unsupported_fields,
                        sanitized_summary={
                            "status": "DISCREPANCY_DETECTED",
                            "cbs_reference_id": str(cbs_ref) if cbs_ref else None,
                            "message": data.get("message", "CBS balance/details mismatch."),
                            "cbs_recorded_principal": data.get("cbs_recorded_principal"),
                            "field_comparisons": field_comps,
                            "discrepancy_fields": discrepancies,
                        },
                    )
                elif outcome_str in ("EXPIRED", "LIQUIDATED"):
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.EXPIRED,
                        result_code="EXPIRED",
                        status_code=200,
                        is_confirmed=False,
                        cbs_reference_id=str(cbs_ref) if cbs_ref else None,
                        checked_at=checked_at,
                        field_comparisons=field_comps,
                        discrepancy_fields=discrepancies,
                        unsupported_fields=unsupported_fields,
                        sanitized_summary={
                            "status": "EXPIRED",
                            "message": "Instrument expired at bank.",
                            "field_comparisons": field_comps,
                        },
                    )
                else:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Http-Bank-Gateway",
                        mode=self.mode,
                        outcome=BankVerificationOutcome.SCHEMA_ERROR,
                        result_code="UNEXPECTED_BANK_OUTCOME",
                        status_code=502,
                        is_confirmed=False,
                        error_code="UNEXPECTED_OUTCOME",
                        error_message=f"Bank response contained unrecognized outcome: '{outcome_str}'",
                        checked_at=checked_at,
                        sanitized_summary={"status": "UNEXPECTED_OUTCOME", "raw_outcome": outcome_str},
                    )

        except httpx.TimeoutException:
            return BankVerificationResult(
                request_id=req_id,
                provider="Http-Bank-Gateway",
                mode=self.mode,
                outcome=BankVerificationOutcome.TIMEOUT,
                result_code="GATEWAY_TIMEOUT",
                status_code=504,
                is_confirmed=False,
                error_code="GATEWAY_TIMEOUT",
                error_message=f"Bank gateway timed out after {self.timeout_seconds}s.",
                checked_at=checked_at,
                sanitized_summary={"status": "TIMEOUT", "timeout_seconds": self.timeout_seconds},
            )
        except (httpx.ConnectError, httpx.NetworkError) as e:
            return BankVerificationResult(
                request_id=req_id,
                provider="Http-Bank-Gateway",
                mode=self.mode,
                outcome=BankVerificationOutcome.UNAVAILABLE,
                result_code="NETWORK_FAILURE",
                status_code=503,
                is_confirmed=False,
                error_code="NETWORK_FAILURE",
                error_message=f"Network error communicating with bank gateway: {type(e).__name__}",
                checked_at=checked_at,
                sanitized_summary={"status": "NETWORK_FAILURE"},
            )
        except Exception as e:
            return BankVerificationResult(
                request_id=req_id,
                provider="Http-Bank-Gateway",
                mode=self.mode,
                outcome=BankVerificationOutcome.UNAVAILABLE,
                result_code="GATEWAY_EXCEPTION",
                status_code=500,
                is_confirmed=False,
                error_code="INTERNAL_ERROR",
                error_message=f"Unexpected error in bank gateway connector: {str(e)}",
                checked_at=checked_at,
                sanitized_summary={"status": "GATEWAY_EXCEPTION"},
            )

    def check_health(self) -> Dict[str, Any]:
        if not self._is_configured():
            return {
                "status": "UNCONFIGURED",
                "provider": "Http-Bank-Gateway",
                "mode": self.mode.value,
                "message": "Gateway base URL and credentials are not configured in environment.",
            }
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.get(f"{self.base_url.rstrip('/')}/health")
                return {
                    "status": "UP" if r.status_code == 200 else "DEGRADED",
                    "http_status": r.status_code,
                    "provider": "Http-Bank-Gateway",
                    "mode": self.mode.value,
                }
        except Exception as e:
            return {
                "status": "DOWN",
                "provider": "Http-Bank-Gateway",
                "mode": self.mode.value,
                "error": type(e).__name__,
            }


class PrismBankVerificationProvider(BaseBankVerificationProvider):
    """
    Stoplight Prism Mock Server Provider.
    Dispatches HTTP requests to the Prism mock server running on PRISM_MOCK_URL.
    Uses Prism's Prefer header ('Prefer: example=...' or 'Prefer: code=...')
    to invoke deterministic mock scenarios according to the version-controlled
    OpenAPI specification.

    All responses are marked SIMULATED with the banner:
    'STOPLIGHT PRISM SIMULATED BANK API — SYNTHETIC DATA'
    """
    SIMULATION_BANNER = "STOPLIGHT PRISM SIMULATED BANK API — SYNTHETIC DATA"

    SCENARIO_MAP = {
        "MATCH": "example=matching_fdr",
        "MATCH_CONFIRMED": "example=matching_fdr",
        "VALID": "example=matching_fdr",
        "MISMATCH": "example=mismatch_amount",
        "MISMATCH_AMOUNT": "example=mismatch_amount",
        "MISMATCH_IDENTIFIER": "example=mismatch_identifier",
        "IFSC_MISMATCH": "example=mismatch_identifier",
        "MISMATCH_DATE": "example=mismatch_date",
        "TENURE_MISMATCH": "example=mismatch_date",
        "EXPIRED": "example=expired_deposit",
        "LIQUIDATED": "example=expired_deposit",
        "UNSUPPORTED": "example=unsupported_fields",
        "UNSUPPORTED_FIELDS": "example=unsupported_fields",
        "NOT_FOUND": "code=404",
        "UNAVAILABLE": "code=503",
        "SERVICE_UNAVAILABLE": "code=503",
        "RATE_LIMITED": "code=429",
        "TIMEOUT": "code=504",
        "SCHEMA_ERROR": "code=400",
        "BAD_REQUEST": "code=400",
        "MALFORMED": "code=502",
    }

    def __init__(self, mock_url: Optional[str] = None, timeout_seconds: Optional[int] = None):
        self.mock_url = (mock_url or getattr(settings, "PRISM_MOCK_URL", "http://prism:4010") or "http://prism:4010").rstrip("/")
        self.timeout_seconds = timeout_seconds or getattr(settings, "BANK_API_TIMEOUT_SECONDS", 10) or 10
        self.mode = BankVerificationMode.SIMULATED

    def verify(
        self,
        payload: BankVerificationPayload,
        scenario: Optional[str] = "MATCH",
    ) -> BankVerificationResult:
        scenario_key = (scenario or "MATCH").upper().strip()
        checked_at = datetime.now(timezone.utc)
        req_id = payload.request_id

        # Direct client-side timeout simulation if explicitly requested
        if scenario_key == "CLIENT_TIMEOUT":
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.TIMEOUT,
                result_code="GATEWAY_TIMEOUT",
                status_code=504,
                is_confirmed=False,
                error_code="GATEWAY_TIMEOUT",
                error_message=f"Prism mock server read timed out after {self.timeout_seconds}s.",
                checked_at=checked_at,
                sanitized_summary={"status": "TIMEOUT", "banner": self.SIMULATION_BANNER},
            )

        prefer_header = self.SCENARIO_MAP.get(scenario_key, f"example={scenario.lower() if scenario else 'matching_fdr'}")

        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": req_id,
            "Prefer": prefer_header,
        }

        request_body: Dict[str, Any] = {
            "request_id": req_id,
            "fdr_number": payload.fdr_number,
            "bank_name": payload.bank_name,
            "principal_amount": float(payload.principal_amount),
            "issue_date": payload.issue_date,
            "maturity_date": payload.maturity_date,
            "beneficiary_name": payload.beneficiary_name,
        }
        if payload.ifsc_code:
            request_body["ifsc_code"] = payload.ifsc_code
        if payload.account_number:
            request_body["account_number"] = payload.account_number

        try:
            with httpx.Client(timeout=float(self.timeout_seconds)) as client:
                resp = client.post(
                    f"{self.mock_url}/v1/fdr-verifications",
                    json=request_body,
                    headers=headers,
                )

                if resp.status_code == 404:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Prism-Bank-API-Mock",
                        mode=BankVerificationMode.SIMULATED,
                        banner=self.SIMULATION_BANNER,
                        outcome=BankVerificationOutcome.NOT_FOUND,
                        result_code="INSTRUMENT_NOT_FOUND",
                        status_code=404,
                        is_confirmed=False,
                        error_code="INSTRUMENT_NOT_FOUND",
                        error_message="Instrument not found in simulated Core Banking registry.",
                        checked_at=checked_at,
                        sanitized_summary={"status": "NOT_FOUND", "banner": self.SIMULATION_BANNER},
                    )

                if resp.status_code == 429:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Prism-Bank-API-Mock",
                        mode=BankVerificationMode.SIMULATED,
                        banner=self.SIMULATION_BANNER,
                        outcome=BankVerificationOutcome.RATE_LIMITED,
                        result_code="RATE_LIMIT_EXCEEDED",
                        status_code=429,
                        is_confirmed=False,
                        error_code="RATE_LIMIT_EXCEEDED",
                        error_message="Simulated Core Banking quota exceeded (HTTP 429).",
                        checked_at=checked_at,
                        sanitized_summary={"status": "RATE_LIMITED", "banner": self.SIMULATION_BANNER},
                    )

                if resp.status_code == 503:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Prism-Bank-API-Mock",
                        mode=BankVerificationMode.SIMULATED,
                        banner=self.SIMULATION_BANNER,
                        outcome=BankVerificationOutcome.UNAVAILABLE,
                        result_code="GATEWAY_UNAVAILABLE",
                        status_code=503,
                        is_confirmed=False,
                        error_code="GATEWAY_UNAVAILABLE",
                        error_message="Simulated Core Banking gateway unavailable (HTTP 503).",
                        checked_at=checked_at,
                        sanitized_summary={"status": "UNAVAILABLE", "banner": self.SIMULATION_BANNER},
                    )

                if resp.status_code == 504:
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Prism-Bank-API-Mock",
                        mode=BankVerificationMode.SIMULATED,
                        banner=self.SIMULATION_BANNER,
                        outcome=BankVerificationOutcome.TIMEOUT,
                        result_code="GATEWAY_TIMEOUT",
                        status_code=504,
                        is_confirmed=False,
                        error_code="GATEWAY_TIMEOUT",
                        error_message="Simulated Core Banking gateway timed out (HTTP 504).",
                        checked_at=checked_at,
                        sanitized_summary={"status": "TIMEOUT", "banner": self.SIMULATION_BANNER},
                    )

                if resp.status_code >= 400 and resp.status_code != 200:
                    try:
                        err_json = resp.json()
                        err_code = err_json.get("error_code", f"HTTP_{resp.status_code}")
                        err_msg = err_json.get("error_message", resp.text)
                    except Exception:
                        err_code = f"HTTP_{resp.status_code}"
                        err_msg = resp.text

                    outcome = (
                        BankVerificationOutcome.UNAUTHORIZED if resp.status_code in (401, 403)
                        else BankVerificationOutcome.SCHEMA_ERROR if resp.status_code in (400, 422, 502)
                        else BankVerificationOutcome.UNAVAILABLE
                    )
                    return BankVerificationResult(
                        request_id=req_id,
                        provider="Prism-Bank-API-Mock",
                        mode=BankVerificationMode.SIMULATED,
                        banner=self.SIMULATION_BANNER,
                        outcome=outcome,
                        result_code=err_code,
                        status_code=resp.status_code,
                        is_confirmed=False,
                        error_code=err_code,
                        error_message=err_msg,
                        checked_at=checked_at,
                        sanitized_summary={"status": "ERROR", "banner": self.SIMULATION_BANNER, "details": err_msg},
                    )

                # 200 OK Response handling
                data = resp.json()
                outcome_str = str(data.get("outcome", "CONFIRMED")).upper()

                try:
                    parsed_outcome = BankVerificationOutcome(outcome_str)
                except ValueError:
                    parsed_outcome = BankVerificationOutcome.CONFIRMED

                comparison = compare_fdr_with_bank_response(payload, data)
                discrepancies = comparison["discrepancies"]
                field_comps = comparison["field_comparisons"]
                unsupported_fields = comparison["unsupported_fields"]

                if discrepancies and parsed_outcome == BankVerificationOutcome.CONFIRMED:
                    parsed_outcome = BankVerificationOutcome.MISMATCH

                summary = {
                    "banner": self.SIMULATION_BANNER,
                    "status": parsed_outcome.value,
                    "bank_name": data.get("bank_name", payload.bank_name),
                    "fdr_number": data.get("fdr_number", payload.fdr_number),
                    "cbs_reference_id": data.get("cbs_reference_id"),
                    "cbs_recorded_principal": str(data.get("cbs_recorded_principal", payload.principal_amount)),
                    "lien_marked_to_aicte": data.get("lien_marked_to_aicte", True),
                    "discrepancy_fields": discrepancies,
                    "unsupported_fields": unsupported_fields,
                    "field_comparisons": field_comps,
                    "message": data.get("message", "Prism simulated response processed."),
                }

                return BankVerificationResult(
                    request_id=req_id,
                    provider="Prism-Bank-API-Mock",
                    mode=BankVerificationMode.SIMULATED,
                    banner=self.SIMULATION_BANNER,
                    outcome=parsed_outcome,
                    result_code=data.get("result_code", f"{parsed_outcome.value}_SIMULATED"),
                    status_code=200,
                    is_confirmed=False,
                    cbs_reference_id=data.get("cbs_reference_id", f"CBS-SIM-{req_id[-8:]}"),
                    checked_at=checked_at,
                    field_comparisons=field_comps,
                    discrepancy_fields=discrepancies,
                    unsupported_fields=unsupported_fields,
                    sanitized_summary=summary,
                )

        except httpx.TimeoutException:
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.TIMEOUT,
                result_code="GATEWAY_TIMEOUT",
                status_code=504,
                is_confirmed=False,
                error_code="GATEWAY_TIMEOUT",
                error_message=f"Prism mock server socket timed out after {self.timeout_seconds}s.",
                checked_at=checked_at,
                sanitized_summary={"status": "TIMEOUT", "banner": self.SIMULATION_BANNER},
            )
        except (httpx.ConnectError, httpx.NetworkError) as e:
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.UNAVAILABLE,
                result_code="PRISM_SERVER_UNREACHABLE",
                status_code=503,
                is_confirmed=False,
                error_code="PRISM_UNAVAILABLE",
                error_message=f"Could not connect to Stoplight Prism mock server at {self.mock_url}: {type(e).__name__}",
                checked_at=checked_at,
                sanitized_summary={"status": "PRISM_UNAVAILABLE", "banner": self.SIMULATION_BANNER},
            )
        except Exception as e:
            return BankVerificationResult(
                request_id=req_id,
                provider="Prism-Bank-API-Mock",
                mode=BankVerificationMode.SIMULATED,
                banner=self.SIMULATION_BANNER,
                outcome=BankVerificationOutcome.SCHEMA_ERROR,
                result_code="PRISM_PARSING_ERROR",
                status_code=500,
                is_confirmed=False,
                error_code="INTERNAL_ERROR",
                error_message=f"Unexpected error handling Prism mock response: {str(e)}",
                checked_at=checked_at,
                sanitized_summary={"status": "ERROR", "banner": self.SIMULATION_BANNER},
            )

    def check_health(self) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=3.0) as client:
                r = client.get(f"{self.mock_url}/health")
                if r.status_code == 200:
                    data = r.json()
                    return {
                        "status": "UP",
                        "provider": "Prism-Bank-API-Mock",
                        "mode": "SIMULATED",
                        "banner": self.SIMULATION_BANNER,
                        "mock_url": self.mock_url,
                        "spec_file": getattr(settings, "OPENAPI_SPEC_PATH", "openapi/bank-verification-api.yaml"),
                        "details": data,
                    }
                else:
                    return {
                        "status": "DEGRADED",
                        "provider": "Prism-Bank-API-Mock",
                        "mode": "SIMULATED",
                        "http_status": r.status_code,
                        "mock_url": self.mock_url,
                    }
        except Exception as e:
            return {
                "status": "DOWN",
                "provider": "Prism-Bank-API-Mock",
                "mode": "SIMULATED",
                "mock_url": self.mock_url,
                "error": type(e).__name__,
            }


def get_bank_provider(provider_type: Optional[str] = None) -> BaseBankVerificationProvider:
    """Factory creating configured bank verification provider instance."""
    p_type = (provider_type or settings.BANK_PROVIDER_TYPE).upper().strip()
    if p_type in ("PRISM", "PRISM_MOCK", "OPENAPI_PRISM", "STOPLIGHT"):
        return PrismBankVerificationProvider()
    if p_type in ("SANDBOX", "HTTP_REST", "LIVE"):
        mode = BankVerificationMode.SANDBOX if p_type == "SANDBOX" else BankVerificationMode.PRODUCTION
        return ConfigurableHttpBankProvider(mode=mode)
    if p_type in ("SIMULATED", "LOCAL_MOCK"):
        return SimulatedBankProvider()
    # Default to Prism if BANK_PROVIDER_TYPE is PRISM, else SimulatedBankProvider
    return PrismBankVerificationProvider() if getattr(settings, "BANK_PROVIDER_TYPE", "").upper() == "PRISM" else SimulatedBankProvider()


class BankVerificationAdapter(ABC):
    """Legacy abstract interface for backwards compatibility with existing callers."""

    @abstractmethod
    def verify_instrument(
        self,
        db: Session,
        fdr: FDRInstrument,
        scenario: str = "MATCH",
        checked_by_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        pass


class SimulatedBankAdapter(BankVerificationAdapter):
    """
    Backwards-compatible wrapper delegating to SimulatedBankProvider.
    Ensures 100% compatibility with all Phase 2-5 tests and endpoints.
    """

    SIMULATION_BANNER = SimulatedBankProvider.SIMULATION_BANNER

    def __init__(self):
        self._provider = SimulatedBankProvider()

    def verify_instrument(
        self,
        db: Session,
        fdr: FDRInstrument,
        scenario: str = "MATCH",
        checked_by_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        req_id = f"SIM-REQ-{uuid.uuid4().hex[:12].upper()}"
        payload = BankVerificationPayload(
            fdr_id=fdr.id,
            bank_name=fdr.bank_name,
            fdr_number=fdr.fdr_number,
            principal_amount=fdr.principal_amount,
            issue_date=fdr.issue_date.isoformat() if hasattr(fdr.issue_date, "isoformat") else str(fdr.issue_date),
            maturity_date=fdr.maturity_date.isoformat() if hasattr(fdr.maturity_date, "isoformat") else str(fdr.maturity_date),
            beneficiary_name=fdr.beneficiary_name,
            request_id=req_id,
        )

        result = self._provider.verify(payload, scenario=scenario)

        # Update FDR source_verification_status based on outcome
        if result.outcome == BankVerificationOutcome.CONFIRMED:
            fdr.source_verification_status = SourceVerificationStatus.SIMULATED_MATCH
        elif result.outcome in (BankVerificationOutcome.MISMATCH, BankVerificationOutcome.EXPIRED):
            fdr.source_verification_status = SourceVerificationStatus.SIMULATED_MISMATCH
            # Idempotently record discrepancy
            field_name = "principal_amount" if result.outcome == BankVerificationOutcome.MISMATCH else "lifecycle_status"
            sub_val = str(fdr.principal_amount) if field_name == "principal_amount" else fdr.status.value
            ext_val = str(result.sanitized_summary.get("cbs_recorded_principal", "0.00")) if field_name == "principal_amount" else "LIQUIDATED_AT_BANK"

            existing_disc = db.query(Discrepancy).filter(
                Discrepancy.fdr_id == fdr.id,
                Discrepancy.field_name == field_name,
                Discrepancy.status == DiscrepancyStatus.OPEN,
            ).first()
            if existing_disc:
                existing_disc.submitted_value = sub_val
                existing_disc.extracted_value = ext_val
            else:
                disc = Discrepancy(
                    id=uuid.uuid4(),
                    fdr_id=fdr.id,
                    field_name=field_name,
                    submitted_value=sub_val,
                    extracted_value=ext_val,
                    severity="CRITICAL",
                    status=DiscrepancyStatus.OPEN,
                    resolution_note=None,
                )
                db.add(disc)
        else:
            fdr.source_verification_status = SourceVerificationStatus.SOURCE_UNAVAILABLE

        # Persist VerificationCheck entity
        check = VerificationCheck(
            id=uuid.uuid4(),
            fdr_id=fdr.id,
            provider=result.provider,
            mode=result.mode.value,
            request_id=result.request_id,
            result=result.result_code,
            response_summary=result.sanitized_summary,
            checked_by=checked_by_id,
            checked_at=result.checked_at,
        )
        db.add(check)

        return {
            "request_id": result.request_id,
            "mode": result.mode.value,
            "banner": result.banner,
            "result": result.result_code,
            "fdr_id": str(fdr.id),
            "checked_at": result.checked_at.isoformat(),
            "summary": result.sanitized_summary,
        }


simulated_bank_adapter = SimulatedBankAdapter()
