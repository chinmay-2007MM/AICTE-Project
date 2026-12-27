from datetime import datetime, timezone
from typing import Dict, List, Optional, Set
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.fdr import FDRInstrument, FDRStatus
from app.models.user import User, UserRole
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus, RenewalLink
from app.services.audit_service import record_audit_event
from app.services.policy_service import policy_engine

# Explicit lifecycle state transitions map
VALID_LIFECYCLE_TRANSITIONS: Dict[FDRStatus, Set[FDRStatus]] = {
    FDRStatus.DRAFT: {FDRStatus.SUBMITTED},
    FDRStatus.SUBMITTED: {FDRStatus.ACTIVE, FDRStatus.DRAFT},
    FDRStatus.ACTIVE: {FDRStatus.EXPIRING, FDRStatus.MATURED, FDRStatus.REPLACED, FDRStatus.RELEASED},
    FDRStatus.EXPIRING: {FDRStatus.MATURED, FDRStatus.REPLACED, FDRStatus.RELEASED, FDRStatus.ACTIVE},
    FDRStatus.MATURED: {FDRStatus.REPLACED, FDRStatus.RELEASED, FDRStatus.CLOSED},
    FDRStatus.REPLACED: {FDRStatus.CLOSED},
    FDRStatus.RELEASED: {FDRStatus.CLOSED},
    FDRStatus.CLOSED: set(),
}


class FDRLifecycleService:
    """
    Service enforcing canonical state transitions, renewal lineage, and release approvals.
    """

    def transition_fdr_status(
        self,
        db: Session,
        fdr: FDRInstrument,
        new_status: FDRStatus,
        actor: User,
        reason: Optional[str] = None,
    ) -> FDRInstrument:
        """
        Validates and executes an instrument lifecycle status transition with transaction rollback on error.
        """
        current_status = fdr.status
        allowed_targets = VALID_LIFECYCLE_TRANSITIONS.get(current_status, set())

        if new_status not in allowed_targets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Illegal state transition from {current_status.value} to {new_status.value}. Permitted targets: {[s.value for s in allowed_targets]}",
            )

        prev_state = {"status": current_status.value}

        if new_status == FDRStatus.ACTIVE:
            # Enforce activation prerequisites: zero unresolved critical discrepancies
            from app.models.verification import Discrepancy, DiscrepancyStatus
            open_critical = list(db.execute(
                select(Discrepancy).where(
                    Discrepancy.fdr_id == fdr.id,
                    Discrepancy.severity == "CRITICAL",
                    Discrepancy.status == DiscrepancyStatus.OPEN,
                )
            ).scalars().all())
            if open_critical:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot activate FDR while critical discrepancies remain open and unresolved.",
                )

        fdr.status = new_status
        new_state = {"status": new_status.value, "reason": reason}

        record_audit_event(
            db=db,
            action="FDR_LIFECYCLE_TRANSITION",
            target_type="fdr_instrument",
            target_id=str(fdr.id),
            actor=actor,
            previous_state=prev_state,
            new_state=new_state,
        )
        return fdr

    def process_renewal_replacement(
        self,
        db: Session,
        prior_fdr: FDRInstrument,
        successor_fdr: FDRInstrument,
        reason: str,
        actor: User,
    ) -> RenewalLink:
        """
        Executes renewal/replacement workflow:
        - Prevents self-reference or cycles.
        - Enforces cross-institution isolation.
        - Acquires row-level locks deterministically to eliminate race conditions.
        - Links prior_fdr to successor_fdr.
        - Transitions prior_fdr to REPLACED.
        - Preserves prior financial records without overwriting.
        """
        if prior_fdr.id == successor_fdr.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An FDR instrument cannot be replaced by itself.",
            )

        if prior_fdr.institution_id != successor_fdr.institution_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot link renewal between instruments of different institutions.",
            )

        # Detect cycle in lineage: trace successors of successor_fdr
        curr_id = successor_fdr.id
        visited: Set[uuid.UUID] = {prior_fdr.id}
        while curr_id:
            if curr_id in visited:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cyclic replacement lineage detected: Operation rejected.",
                )
            visited.add(curr_id)
            next_inst = db.get(FDRInstrument, curr_id)
            curr_id = next_inst.successor_fdr_id if next_inst else None

        # Trace predecessors of prior_fdr
        curr_pred_id = prior_fdr.id
        pred_visited: Set[uuid.UUID] = {successor_fdr.id}
        while curr_pred_id:
            if curr_pred_id in pred_visited:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cyclic replacement lineage detected: Operation rejected.",
                )
            pred_visited.add(curr_pred_id)
            p_inst = db.get(FDRInstrument, curr_pred_id)
            curr_pred_id = p_inst.predecessor_fdr_id if p_inst else None

        # Acquire row-level locks in deterministic ID order to prevent deadlocks and race conditions
        ids = sorted([prior_fdr.id, successor_fdr.id])
        locked_map = {}
        for fid in ids:
            inst = db.execute(
                select(FDRInstrument).where(FDRInstrument.id == fid).with_for_update()
            ).scalars().first()
            if not inst:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FDR {fid} not found.")
            locked_map[fid] = inst

        locked_prior = locked_map[prior_fdr.id]
        locked_successor = locked_map[successor_fdr.id]

        if locked_prior.successor_fdr_id is not None or locked_prior.status == FDRStatus.REPLACED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Prior FDR instrument has already been renewed or replaced.",
            )

        if locked_successor.predecessor_fdr_id is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Successor FDR instrument already has an assigned predecessor in a renewal chain.",
            )

        if locked_successor.status in {FDRStatus.REPLACED, FDRStatus.RELEASED, FDRStatus.CLOSED}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Successor FDR is in ineligible status {locked_successor.status.value}.",
            )

        # Verify prior FDR is in an eligible status
        eligible_prior = {FDRStatus.ACTIVE, FDRStatus.EXPIRING, FDRStatus.MATURED}
        if locked_prior.status not in eligible_prior:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot replace FDR in status {locked_prior.status.value}. Must be ACTIVE, EXPIRING, or MATURED.",
            )

        locked_prior.status = FDRStatus.REPLACED
        locked_prior.successor_fdr_id = locked_successor.id
        locked_successor.predecessor_fdr_id = locked_prior.id

        link = RenewalLink(
            id=uuid.uuid4(),
            prior_fdr_id=locked_prior.id,
            successor_fdr_id=locked_successor.id,
            reason=reason,
            created_by=actor.id,
        )
        db.add(link)

        record_audit_event(
            db=db,
            action="FDR_REPLACEMENT_LINKED",
            target_type="fdr_instrument",
            target_id=str(locked_successor.id),
            actor=actor,
            event_metadata={
                "prior_fdr_id": str(locked_prior.id),
                "successor_fdr_id": str(locked_successor.id),
                "reason": reason,
            },
        )
        return link

    def submit_release_request(
        self,
        db: Session,
        fdr: FDRInstrument,
        reason: str,
        applicant: User,
    ) -> ReleaseRequest:
        """Submits a formal release request with row-level locking to prevent concurrent duplicates."""
        # Row-lock the FDR instrument
        locked_fdr = db.execute(
            select(FDRInstrument).where(FDRInstrument.id == fdr.id).with_for_update()
        ).scalars().first()
        if not locked_fdr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR instrument not found.")

        # Ensure no active pending or under-review release requests exist for this FDR
        existing_query = (
            select(ReleaseRequest)
            .where(
                ReleaseRequest.fdr_id == locked_fdr.id,
                ReleaseRequest.status.in_([
                    ReleaseRequestStatus.PENDING,
                    ReleaseRequestStatus.UNDER_REVIEW,
                    ReleaseRequestStatus.APPROVED,
                ]),
            )
            .with_for_update()
        )
        existing = db.execute(existing_query).scalars().first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A release request for this FDR is already pending or under review.",
            )

        if locked_fdr.status not in {FDRStatus.ACTIVE, FDRStatus.EXPIRING, FDRStatus.MATURED}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot request release for FDR in status {locked_fdr.status.value}.",
            )

        req = ReleaseRequest(
            id=uuid.uuid4(),
            fdr_id=locked_fdr.id,
            requested_by=applicant.id,
            reason=reason,
            status=ReleaseRequestStatus.PENDING,
        )
        db.add(req)

        record_audit_event(
            db=db,
            action="RELEASE_REQUEST_SUBMITTED",
            target_type="release_request",
            target_id=str(req.id),
            actor=applicant,
            event_metadata={"fdr_id": str(locked_fdr.id), "reason": reason},
        )
        return req

    def review_release_request(
        self,
        db: Session,
        request_id: uuid.UUID,
        decision: str,  # 'APPROVED', 'REJECTED', 'RETURNED'
        reason_text: str,
        officer: User,
    ) -> ReleaseRequest:
        """
        Executes officer decision on a release request:
        - Acquires row lock on release request to serialize concurrent decisions.
        - Evaluates policy prerequisites for approvals.
        - Enforces valid transition states for rejections and returns.
        - Enforces mandatory reason text for all outcomes.
        """
        req = db.execute(
            select(ReleaseRequest).where(ReleaseRequest.id == request_id).with_for_update()
        ).scalars().first()
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Release request not found.")

        fdr = db.get(FDRInstrument, req.fdr_id)
        if not fdr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated FDR instrument not found.")

        decision_upper = decision.upper().strip()
        now = datetime.now(timezone.utc)

        if decision_upper == "APPROVED":
            # Run policy engine
            eval_result = policy_engine.evaluate_release_approval(
                db=db,
                actor=officer,
                release_request=req,
                fdr=fdr,
            )
            req.policy_check_results = eval_result

            if not eval_result["allowed"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "message": "Policy requirements not met for release approval.",
                        "reason_codes": eval_result["reason_codes"],
                        "details": eval_result["details"],
                    },
                )

            req.status = ReleaseRequestStatus.APPROVED
            req.decision_reason = reason_text
            req.decision_at = now
            req.reviewer_id = officer.id

        elif decision_upper == "REJECTED":
            if req.status not in {ReleaseRequestStatus.PENDING, ReleaseRequestStatus.UNDER_REVIEW}:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot reject request in status {req.status.value}. Expected PENDING or UNDER_REVIEW.",
                )
            if not reason_text or len(reason_text.strip()) < 5:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory rejection reason (minimum 5 characters) must be provided.",
                )
            req.status = ReleaseRequestStatus.REJECTED
            req.decision_reason = reason_text
            req.decision_at = now
            req.reviewer_id = officer.id

        elif decision_upper == "RETURNED":
            if req.status not in {ReleaseRequestStatus.PENDING, ReleaseRequestStatus.UNDER_REVIEW}:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot return request in status {req.status.value}. Expected PENDING or UNDER_REVIEW.",
                )
            if not reason_text or len(reason_text.strip()) < 5:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory return reason / correction instructions must be provided.",
                )
            req.status = ReleaseRequestStatus.RETURNED
            req.decision_reason = reason_text
            req.decision_at = now
            req.reviewer_id = officer.id

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid decision '{decision}'. Must be APPROVED, REJECTED, or RETURNED.",
            )

        record_audit_event(
            db=db,
            action=f"RELEASE_REQUEST_{req.status.value}",
            target_type="release_request",
            target_id=str(req.id),
            actor=officer,
            previous_state={"status": ReleaseRequestStatus.UNDER_REVIEW.value},
            new_state={"status": req.status.value, "reason": reason_text},
        )
        return req

    def complete_release(
        self,
        db: Session,
        request_id: uuid.UUID,
        discharge_evidence: str,
        officer: User,
    ) -> ReleaseRequest:
        """
        Finalizes an approved release request upon receiving bank discharge evidence.
        Uses row-level locking to prevent duplicate completion executions.
        Updates FDR status to RELEASED.
        """
        req = db.execute(
            select(ReleaseRequest).where(ReleaseRequest.id == request_id).with_for_update()
        ).scalars().first()
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Release request not found.")

        if req.status != ReleaseRequestStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot complete release. Request is in status {req.status.value}, expected APPROVED.",
            )

        fdr = db.execute(
            select(FDRInstrument).where(FDRInstrument.id == req.fdr_id).with_for_update()
        ).scalars().first()
        if not fdr:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FDR not found.")

        req.status = ReleaseRequestStatus.COMPLETED
        req.discharge_evidence = discharge_evidence
        fdr.status = FDRStatus.RELEASED

        record_audit_event(
            db=db,
            action="RELEASE_COMPLETED",
            target_type="release_request",
            target_id=str(req.id),
            actor=officer,
            event_metadata={
                "fdr_id": str(fdr.id),
                "discharge_evidence": discharge_evidence,
            },
        )
        return req


fdr_lifecycle_service = FDRLifecycleService()
