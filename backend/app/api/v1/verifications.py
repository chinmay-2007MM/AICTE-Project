from datetime import datetime, timezone
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.bank_adapter import simulated_bank_adapter
from app.core.database import get_db
from app.core.security import enforce_institution_scope, get_current_user, require_roles
from app.models.fdr import FDRInstrument
from app.models.user import User, UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus, VerificationCheck
from app.schemas.verification import (
    DiscrepancyResolveRequest,
    DiscrepancyResponse,
    ProviderStatusResponse,
    VerificationExecuteRequest,
    VerificationResponse,
    VerificationScenarioItem,
    VerificationSimulateRequest,
)
from app.services.audit_service import record_audit_event
from app.services.bank_verification_service import bank_verification_service

router = APIRouter(tags=["Verification & Discrepancy Management"])


@router.post(
    "/fdrs/{fdr_id}/verify/simulate",
    response_model=VerificationResponse,
    summary="Simulate Bank Verification Check",
    description="Invokes the simulated bank verification adapter with specified outcome scenario (MATCH, MISMATCH, EXPIRED, UNAVAILABLE).",
)
def simulate_verification(
    fdr_id: uuid.UUID,
    req: VerificationSimulateRequest,
    current_user: User = Depends(require_roles(UserRole.VERIFICATION_OFFICER, UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")

    result = simulated_bank_adapter.verify_instrument(
        db=db,
        fdr=fdr,
        scenario=req.scenario,
        checked_by_id=current_user.id,
    )

    record_audit_event(
        db=db,
        action="BANK_VERIFICATION_CHECK_EXECUTED",
        target_type="fdr_instrument",
        target_id=str(fdr.id),
        actor=current_user,
        event_metadata={"scenario": req.scenario, "result": result["result"], "mode": "SIMULATED"},
    )
    db.commit()

    return VerificationResponse(
        request_id=result["request_id"],
        mode=result["mode"],
        banner=result["banner"],
        result=result["result"],
        fdr_id=result["fdr_id"],
        checked_at=result["checked_at"],
        summary=result["summary"],
    )


@router.post(
    "/fdrs/{fdr_id}/verify",
    response_model=VerificationResponse,
    summary="Execute Bank Verification Check",
    description="Dispatches verification to the configured banking provider (Simulated, Sandbox, or HTTP REST Gateway) with concurrency locking and financial guardrails.",
)
def execute_verification(
    fdr_id: uuid.UUID,
    req: Optional[VerificationExecuteRequest] = None,
    current_user: User = Depends(require_roles(UserRole.VERIFICATION_OFFICER, UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    req_obj = req or VerificationExecuteRequest()
    result = bank_verification_service.execute_verification(
        db=db,
        fdr=fdr,
        actor=current_user,
        scenario=req_obj.scenario,
        provider_override=req_obj.provider_override,
    )
    db.commit()

    opa_info = result.sanitized_summary.get("opa_evaluation") or {}

    return VerificationResponse(
        request_id=result.request_id,
        mode=result.mode.value,
        provider=result.provider,
        banner=result.banner,
        result=result.result_code,
        fdr_id=str(fdr.id),
        checked_at=result.checked_at.isoformat(),
        is_confirmed=result.is_confirmed,
        status_code=result.status_code,
        error_code=result.error_code,
        cbs_reference_id=result.cbs_reference_id,
        field_comparisons=result.field_comparisons,
        discrepancy_fields=result.discrepancy_fields,
        unsupported_fields=result.unsupported_fields,
        opa_decision=opa_info.get("decision"),
        opa_reason_codes=opa_info.get("reason_codes", []),
        summary=result.sanitized_summary,
    )


@router.get(
    "/verifications/scenarios",
    response_model=List[VerificationScenarioItem],
    summary="List Supported Bank Verification Mock Scenarios",
    description="Returns deterministic scenarios supported by Stoplight Prism mock server and local bank simulator.",
)
def list_verification_scenarios(
    current_user: User = Depends(get_current_user),
):
    return [
        VerificationScenarioItem(
            scenario_id="MATCH",
            name="Confirmed Deposit (Match)",
            description="Instrument confirmed by simulated CBS registry. All parameters match.",
            expected_status_code=200,
            expected_outcome="CONFIRMED",
            prefer_header="example=matching_fdr",
        ),
        VerificationScenarioItem(
            scenario_id="MISMATCH_AMOUNT",
            name="Principal Amount Mismatch",
            description="CBS recorded deposit amount differs from submitted FDR amount.",
            expected_status_code=200,
            expected_outcome="MISMATCH",
            prefer_header="example=mismatch_amount",
        ),
        VerificationScenarioItem(
            scenario_id="MISMATCH_IDENTIFIER",
            name="IFSC / Branch Identifier Mismatch",
            description="Branch IFSC code does not match CBS record. Lien not marked to AICTE.",
            expected_status_code=200,
            expected_outcome="MISMATCH",
            prefer_header="example=mismatch_identifier",
        ),
        VerificationScenarioItem(
            scenario_id="MISMATCH_DATE",
            name="Maturity Date / Tenure Mismatch",
            description="CBS deposit tenure differs from submitted maturity date.",
            expected_status_code=200,
            expected_outcome="MISMATCH",
            prefer_header="example=mismatch_date",
        ),
        VerificationScenarioItem(
            scenario_id="EXPIRED",
            name="Expired or Liquidated Deposit",
            description="Fixed deposit has matured and was liquidated or transferred.",
            expected_status_code=200,
            expected_outcome="EXPIRED",
            prefer_header="example=expired_deposit",
        ),
        VerificationScenarioItem(
            scenario_id="UNSUPPORTED_FIELDS",
            name="Confirmed with Unsupported Fields",
            description="Core FDR confirmed; secondary fields (nominee, renewal) unsupported by gateway.",
            expected_status_code=200,
            expected_outcome="CONFIRMED",
            prefer_header="example=unsupported_fields",
        ),
        VerificationScenarioItem(
            scenario_id="NOT_FOUND",
            name="Instrument Not Found (404)",
            description="FDR certificate number does not exist in CBS records.",
            expected_status_code=404,
            expected_outcome="NOT_FOUND",
            prefer_header="code=404",
        ),
        VerificationScenarioItem(
            scenario_id="UNAVAILABLE",
            name="Bank Service Unavailable (503)",
            description="CBS verification gateway is temporarily offline or down for maintenance.",
            expected_status_code=503,
            expected_outcome="UNAVAILABLE",
            prefer_header="code=503",
        ),
        VerificationScenarioItem(
            scenario_id="RATE_LIMITED",
            name="Rate Limit Exceeded (429)",
            description="Bank gateway request quota exceeded. Cooldown required.",
            expected_status_code=429,
            expected_outcome="RATE_LIMITED",
            prefer_header="code=429",
        ),
        VerificationScenarioItem(
            scenario_id="TIMEOUT",
            name="Gateway Timeout (504)",
            description="Bank gateway socket read timed out.",
            expected_status_code=504,
            expected_outcome="TIMEOUT",
            prefer_header="code=504",
        ),
    ]


@router.get(
    "/verifications/contract",
    summary="Get Bank Verification OpenAPI Specification Metadata",
    description="Returns metadata about the version-controlled bank verification OpenAPI 3.1.0 contract.",
)
def get_verification_contract_metadata(
    current_user: User = Depends(get_current_user),
):
    import os
    spec_path = "openapi/bank-verification-api.yaml"
    exists = os.path.exists(spec_path)
    return {
        "spec_file": spec_path,
        "format": "OpenAPI 3.1.0",
        "title": "AICTE Scheduled Bank FDR Verification API",
        "version": "1.0.0",
        "exists_on_disk": exists,
        "mock_engine": "Stoplight Prism v5.15.10",
        "mock_server_url": "http://prism:4010",
        "endpoints": [
            {"path": "/health", "method": "GET", "summary": "Gateway Health Check"},
            {"path": "/v1/fdr-verifications", "method": "POST", "summary": "Verify FDR Instrument"},
            {"path": "/v1/fdr-verifications/{request_id}", "method": "GET", "summary": "Retrieve Verification Record"},
        ],
    }


@router.get(
    "/verifications/provider-status",
    response_model=ProviderStatusResponse,
    summary="Get Banking Provider Status & Integration Readiness",
    description="Returns diagnostic status of the bank verification adapter, supported Scheduled Commercial Banks, and prerequisites for live integration.",
)
def get_provider_status(
    current_user: User = Depends(get_current_user),
):
    return bank_verification_service.get_provider_status()


@router.get(
    "/fdrs/{fdr_id}/verifications",
    summary="List Verification Checks",
)
def list_verifications(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    query = (
        select(VerificationCheck)
        .where(VerificationCheck.fdr_id == fdr_id)
        .order_by(VerificationCheck.checked_at.desc())
    )
    checks = list(db.execute(query).scalars().all())
    return [
        {
            "id": str(c.id),
            "fdr_id": str(c.fdr_id),
            "provider": c.provider,
            "mode": c.mode,
            "request_id": c.request_id,
            "result": c.result,
            "summary": c.response_summary,
            "checked_at": c.checked_at.isoformat(),
        }
        for c in checks
    ]


@router.get(
    "/fdrs/{fdr_id}/discrepancies",
    response_model=List[DiscrepancyResponse],
    summary="List FDR Discrepancies",
)
def list_discrepancies(
    fdr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fdr = db.get(FDRInstrument, fdr_id)
    if not fdr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")
    enforce_institution_scope(current_user, fdr.institution_id)

    query = (
        select(Discrepancy)
        .where(Discrepancy.fdr_id == fdr_id)
        .order_by(Discrepancy.created_at.desc())
    )
    return list(db.execute(query).scalars().all())


@router.post(
    "/discrepancies/{discrepancy_id}/resolve",
    response_model=DiscrepancyResponse,
    summary="Resolve or Waive Discrepancy",
    description="Resolves or waives a detected field mismatch with a mandatory explanation.",
)
def resolve_discrepancy(
    discrepancy_id: uuid.UUID,
    req: DiscrepancyResolveRequest,
    current_user: User = Depends(require_roles(UserRole.VERIFICATION_OFFICER, UserRole.APPROVAL_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
):
    disc = db.get(Discrepancy, discrepancy_id)
    if not disc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discrepancy record not found.")

    if disc.status != DiscrepancyStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Discrepancy is already in status '{disc.status.value}' and cannot be resolved again.",
        )

    action_upper = req.action.upper().strip()
    if action_upper == "RESOLVE":
        disc.status = DiscrepancyStatus.RESOLVED
    elif action_upper == "WAIVE":
        disc.status = DiscrepancyStatus.WAIVED_WITH_REASON
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Action must be 'RESOLVE' or 'WAIVE'.",
        )

    disc.resolution_note = req.resolution_note.strip()
    disc.resolved_by = current_user.id
    disc.resolved_at = datetime.now(timezone.utc)

    record_audit_event(
        db=db,
        action=f"DISCREPANCY_{disc.status.value}",
        target_type="discrepancy",
        target_id=str(disc.id),
        actor=current_user,
        event_metadata={
            "fdr_id": str(disc.fdr_id),
            "field_name": disc.field_name,
            "resolution_note": disc.resolution_note,
        },
    )
    db.commit()
    db.refresh(disc)
    return disc
