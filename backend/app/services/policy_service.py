from datetime import datetime, timezone
import logging
import re
import time
from typing import Any, Dict, List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.fdr import FDRInstrument, FDRStatus
from app.models.policy import (
    Policy,
    PolicyCategory,
    PolicyDecision,
    PolicyEvaluationLog,
    PolicyStatus,
    PolicyVersion,
)
from app.models.user import User, UserRole
from app.models.verification import Discrepancy, DiscrepancyStatus
from app.models.workflow import ReleaseRequest, ReleaseRequestStatus
from app.services.audit_service import record_audit_event
from app.services.opa_client import (
    OPAClient,
    OPAConnectionError,
    OPAPolicyCompilationError,
    opa_client,
)
from app.services.rego_compiler import rego_compiler

logger = logging.getLogger("fdrpravah.policy_service")


class PolicyService:
    """
    Unified Policy Lifecycle Management and OPA Evaluation Service.
    Enforces separation of duties, immutable versioning, optimistic locking,
    auditing, and real-time policy evaluation against Open Policy Agent.
    """

    def __init__(self, opa: Optional[OPAClient] = None):
        self.opa = opa or opa_client

    def get_policy_package_path(self, category: str, code: str) -> str:
        """Returns standard OPA package path for a given category and policy code."""
        cat_slug = re.sub(r"[^a-zA-Z0-9_]", "_", category.lower())
        code_slug = re.sub(r"[^a-zA-Z0-9_]", "_", code.lower())
        return f"fdrpravah.policies.{cat_slug}.{code_slug}"

    def get_opa_module_id(self, category: str, code: str) -> str:
        """Returns standard OPA module identifier for policy storage."""
        cat_slug = re.sub(r"[^a-zA-Z0-9_]", "_", category.lower())
        code_slug = re.sub(r"[^a-zA-Z0-9_]", "_", code.lower())
        return f"fdr_{cat_slug}_{code_slug}"

    # -------------------------------------------------------------------------
    # Policy Lifecycle: Drafting, Testing, Submitting, Approving, Activating
    # -------------------------------------------------------------------------

    def create_policy_draft(
        self,
        db: Session,
        actor: User,
        data: Dict[str, Any],
    ) -> Policy:
        """
        Creates a new policy with version 1 in DRAFT status.
        Actor must have VERIFICATION_OFFICER, APPROVAL_OFFICER, or SYSTEM_ADMIN role.
        """
        allowed_roles = {
            UserRole.VERIFICATION_OFFICER.value,
            UserRole.APPROVAL_OFFICER.value,
            UserRole.SYSTEM_ADMIN.value,
        }
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User role not authorized to author policies.",
            )

        code = data["code"].strip().upper()
        # Verify unique code
        existing = db.execute(select(Policy).where(Policy.code == code)).scalars().first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Policy with code '{code}' already exists.",
            )

        category = data["category"].strip().upper()
        if category not in [c.value for c in PolicyCategory]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid policy category '{category}'. Allowed: {[c.value for c in PolicyCategory]}",
            )

        rules_def = data.get("rules", {"default_decision": "ALLOW", "rules": []})

        # Compile and validate Rego code
        try:
            rego_code = rego_compiler.compile_to_rego(category, code, rules_def)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rule compilation error: {str(e)}",
            )

        policy = Policy(
            id=uuid.uuid4(),
            code=code,
            name=data["name"].strip(),
            description=data.get("description"),
            category=category,
            status=PolicyStatus.DRAFT.value,
            institution_id=data.get("institution_id"),
            is_system=bool(data.get("is_system", False)),
        )
        db.add(policy)
        db.flush()

        version = PolicyVersion(
            id=uuid.uuid4(),
            policy_id=policy.id,
            version_number=1,
            status=PolicyStatus.DRAFT.value,
            rules=rules_def,
            rego_code=rego_code,
            change_summary=data.get("change_summary", "Initial policy draft created"),
            created_by=actor.id,
            effective_from=data.get("effective_from"),
            effective_to=data.get("effective_to"),
        )
        db.add(version)
        db.flush()

        record_audit_event(
            db=db,
            action="POLICY_DRAFT_CREATED",
            target_type="policy",
            target_id=str(policy.id),
            actor=actor,
            new_state={
                "code": policy.code,
                "version": 1,
                "category": policy.category,
                "status": policy.status,
            },
        )
        db.commit()
        db.refresh(policy)
        return policy

    def update_policy_draft(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        data: Dict[str, Any],
    ) -> PolicyVersion:
        """
        Updates an existing DRAFT version, or creates a new DRAFT version if
        the policy currently has an ACTIVE or APPROVED version.
        """
        policy = db.get(Policy, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

        # Check tenant isolation
        if policy.institution_id and actor.role == UserRole.INSTITUTION_STAFF.value:
            if actor.institution_id != policy.institution_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-institution access denied.")

        rules_def = data.get("rules", {"default_decision": "ALLOW", "rules": []})
        try:
            rego_code = rego_compiler.compile_to_rego(policy.category, policy.code, rules_def)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rule compilation error: {str(e)}",
            )

        # Find latest version
        latest_version = (
            db.execute(
                select(PolicyVersion)
                .where(PolicyVersion.policy_id == policy.id)
                .order_by(PolicyVersion.version_number.desc())
            )
            .scalars()
            .first()
        )

        if latest_version and latest_version.status in (PolicyStatus.DRAFT.value, PolicyStatus.VALIDATED.value):
            # Update existing draft
            latest_version.rules = rules_def
            latest_version.rego_code = rego_code
            latest_version.change_summary = data.get("change_summary", latest_version.change_summary)
            if "name" in data:
                policy.name = data["name"].strip()
            if "description" in data:
                policy.description = data["description"]
            target_version = latest_version
        else:
            # Policy is active or previous version is approved/retired -> Create new incremented draft version
            next_version_num = (latest_version.version_number + 1) if latest_version else 1
            target_version = PolicyVersion(
                id=uuid.uuid4(),
                policy_id=policy.id,
                version_number=next_version_num,
                status=PolicyStatus.DRAFT.value,
                rules=rules_def,
                rego_code=rego_code,
                change_summary=data.get("change_summary", f"Revision v{next_version_num}"),
                created_by=actor.id,
                effective_from=data.get("effective_from"),
                effective_to=data.get("effective_to"),
            )
            db.add(target_version)
            if "name" in data:
                policy.name = data["name"].strip()
            if "description" in data:
                policy.description = data["description"]

        db.commit()
        db.refresh(target_version)
        return target_version

    def test_policy(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        version_id: Optional[uuid.UUID],
        sample_input: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Executes a dry-run test of a policy version against OPA.
        Temporarily publishes a sandbox module to OPA, evaluates sample_input, and cleans up.
        """
        policy = db.get(Policy, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

        if version_id:
            version = db.get(PolicyVersion, version_id)
        else:
            version = (
                db.execute(
                    select(PolicyVersion)
                    .where(PolicyVersion.policy_id == policy.id)
                    .order_by(PolicyVersion.version_number.desc())
                )
                .scalars()
                .first()
            )

        if not version:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy version not found.")

        # Sandbox identifier to avoid colliding with active production rules
        sandbox_id = f"sandbox_{uuid.uuid4().hex[:8]}"
        sandbox_pkg = f"fdrpravah.sandbox.{sandbox_id}"

        # Replace package declaration for sandbox execution
        sandbox_rego = re.sub(
            r"package\s+fdrpravah\.policies\.[a-zA-Z0-9_.]+",
            f"package {sandbox_pkg}",
            version.rego_code,
        )

        try:
            # Publish temporary sandbox policy
            self.opa.publish_policy(sandbox_id, sandbox_rego)
            # Evaluate input
            result = self.opa.evaluate(sandbox_pkg, sample_input, strict=True)
            # Clean up sandbox
            self.opa.delete_policy(sandbox_id)

            # Persist test results on version
            version.test_results = {
                "tested_at": datetime.now(timezone.utc).isoformat(),
                "tested_by": str(actor.id),
                "outcome": result["decision"],
                "allowed": result["allowed"],
                "reason_codes": result["reason_codes"],
                "sample_input": sample_input,
            }
            if version.status == PolicyStatus.DRAFT.value:
                version.status = PolicyStatus.VALIDATED.value
            db.commit()

            return {
                "policy_id": str(policy.id),
                "version_number": version.version_number,
                "status": version.status,
                "result": result,
            }
        except (OPAPolicyCompilationError, OPAConnectionError) as exc:
            # Ensure cleanup
            self.opa.delete_policy(sandbox_id)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"OPA policy test execution error: {str(exc)}",
            )

    def submit_policy_for_approval(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        version_id: uuid.UUID,
    ) -> PolicyVersion:
        """
        Submits a DRAFT or VALIDATED version for officer approval.
        """
        version = db.get(PolicyVersion, version_id)
        if not version or version.policy_id != policy_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy version not found.")

        if version.status not in (PolicyStatus.DRAFT.value, PolicyStatus.VALIDATED.value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot submit version in status '{version.status}'. Expected DRAFT or VALIDATED.",
            )

        version.status = PolicyStatus.SUBMITTED.value
        record_audit_event(
            db=db,
            action="POLICY_SUBMITTED_FOR_APPROVAL",
            target_type="policy_version",
            target_id=str(version.id),
            actor=actor,
            event_metadata={
                "policy_id": str(policy_id),
                "version_number": version.version_number,
            },
        )
        db.commit()
        db.refresh(version)
        return version

    def review_policy_version(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        version_id: uuid.UUID,
        approved: bool,
        reason: Optional[str] = None,
    ) -> PolicyVersion:
        """
        Reviews submitted policy version.
        Enforces Separation of Duties: Policy author CANNOT approve their own policy.
        Only APPROVAL_OFFICER or SYSTEM_ADMIN can approve.
        """
        version = db.get(PolicyVersion, version_id)
        if not version or version.policy_id != policy_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy version not found.")

        allowed_roles = {UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value}
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Approval Officers or System Admins can review policy proposals.",
            )

        # Enforce Separation of Duties (SoD)
        if version.created_by == actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Separation of duties violation: An author cannot approve their own policy.",
            )

        if version.status != PolicyStatus.SUBMITTED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot review version in status '{version.status}'. Must be SUBMITTED.",
            )

        if approved:
            version.status = PolicyStatus.APPROVED.value
            version.approved_by = actor.id
            version.rejection_reason = None
            action = "POLICY_VERSION_APPROVED"
        else:
            if not reason or len(reason.strip()) < 5:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Mandatory rejection reason (min 5 chars) is required.",
                )
            version.status = PolicyStatus.DRAFT.value
            version.rejection_reason = reason.strip()
            action = "POLICY_VERSION_REJECTED"

        record_audit_event(
            db=db,
            action=action,
            target_type="policy_version",
            target_id=str(version.id),
            actor=actor,
            event_metadata={
                "policy_id": str(policy_id),
                "version_number": version.version_number,
                "approved": approved,
                "reason": reason,
            },
        )
        db.commit()
        db.refresh(version)
        return version

    def activate_policy_version(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        version_id: uuid.UUID,
        reason: Optional[str] = None,
    ) -> Policy:
        """
        Activates an approved version.
        Publishes the compiled Rego code to live OPA engine.
        Supersedes any existing active version for this policy.
        """
        policy = db.get(Policy, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

        version = db.get(PolicyVersion, version_id)
        if not version or version.policy_id != policy_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy version not found.")

        allowed_roles = {UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value}
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Approval Officers or System Admins can activate policies.",
            )

        if version.status in (PolicyStatus.DRAFT.value, PolicyStatus.SUBMITTED.value):
            # Direct promotion to APPROVED for System Admin and Approval Officer
            version.status = PolicyStatus.APPROVED.value
            version.approved_by = actor.id

        if version.status not in (
            PolicyStatus.APPROVED.value,
            PolicyStatus.ACTIVE.value,
            PolicyStatus.SUPERSEDED.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot activate policy in status '{version.status}'. Must be APPROVED, DRAFT, or previously SUPERSEDED.",
            )

        # Publish to real OPA
        opa_module_id = self.get_opa_module_id(policy.category, policy.code)
        try:
            self.opa.publish_policy(opa_module_id, version.rego_code)
        except Exception as e:
            logger.error(f"Failed to publish policy to OPA engine: {e}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to publish active policy to OPA engine: {str(e)}",
            )

        # Mark previous active version as SUPERSEDED
        if policy.active_version_id and policy.active_version_id != version.id:
            old_version = db.get(PolicyVersion, policy.active_version_id)
            if old_version:
                old_version.status = PolicyStatus.SUPERSEDED.value

        version.status = PolicyStatus.ACTIVE.value
        version.activated_by = actor.id

        policy.status = PolicyStatus.ACTIVE.value
        policy.active_version_id = version.id

        record_audit_event(
            db=db,
            action="POLICY_VERSION_ACTIVATED",
            target_type="policy",
            target_id=str(policy.id),
            actor=actor,
            event_metadata={
                "version_number": version.version_number,
                "opa_module_id": opa_module_id,
                "reason": reason,
            },
        )
        db.commit()
        db.refresh(policy)
        return policy

    def rollback_policy(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        target_version_number: int,
        reason: str,
    ) -> Policy:
        """
        Performs a controlled rollback to a previously approved/active version.
        Mandatory reason required. Re-publishes target version Rego to OPA.
        """
        allowed_roles = {UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value}
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Approval Officers or System Admins can rollback policies.",
            )

        if not reason or len(reason.strip()) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mandatory rollback reason (min 5 chars) is required.",
            )

        policy = db.get(Policy, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

        target_version = (
            db.execute(
                select(PolicyVersion)
                .where(
                    PolicyVersion.policy_id == policy.id,
                    PolicyVersion.version_number == target_version_number,
                )
            )
            .scalars()
            .first()
        )

        if not target_version:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target version v{target_version_number} not found.",
            )

        if target_version.status not in (
            PolicyStatus.APPROVED.value,
            PolicyStatus.SUPERSEDED.value,
            PolicyStatus.ACTIVE.value,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot rollback to unapproved version in status '{target_version.status}'.",
            )

        return self.activate_policy_version(
            db=db,
            actor=actor,
            policy_id=policy.id,
            version_id=target_version.id,
            reason=f"Rollback to v{target_version_number}: {reason.strip()}",
        )

    def retire_policy(
        self,
        db: Session,
        actor: User,
        policy_id: uuid.UUID,
        reason: str,
    ) -> Policy:
        """
        Retires an active policy and removes it from the OPA engine.
        """
        allowed_roles = {UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value}
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Approval Officers or System Admins can retire policies.",
            )

        policy = db.get(Policy, policy_id)
        if not policy:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")

        if policy.active_version_id:
            active_version = db.get(PolicyVersion, policy.active_version_id)
            if active_version:
                active_version.status = PolicyStatus.RETIRED.value
            policy.active_version_id = None

        policy.status = PolicyStatus.RETIRED.value
        opa_module_id = self.get_opa_module_id(policy.category, policy.code)
        self.opa.delete_policy(opa_module_id)

        record_audit_event(
            db=db,
            action="POLICY_RETIRED",
            target_type="policy",
            target_id=str(policy.id),
            actor=actor,
            event_metadata={"reason": reason},
        )
        db.commit()
        db.refresh(policy)
        return policy

    # -------------------------------------------------------------------------
    # Real-Time Workflow Policy Evaluation
    # -------------------------------------------------------------------------

    def evaluate_workflow_policy(
        self,
        category: PolicyCategory,
        action: str,
        input_data: Dict[str, Any],
        db: Session,
        actor: Optional[User] = None,
        target_type: str = "workflow",
        target_id: Optional[str] = None,
        institution_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates active dynamic OPA policies matching category and tenant scope.
        Logs every evaluation with sanitized input and latency into PolicyEvaluationLog.
        """
        # Find active policies for category matching tenant scope or system global
        query = select(Policy).where(
            Policy.category == category.value,
            Policy.status == PolicyStatus.ACTIVE.value,
        )
        if institution_id:
            query = query.where(
                or_(
                    Policy.institution_id == institution_id,
                    Policy.institution_id.is_(None),
                )
            )
        else:
            query = query.where(Policy.institution_id.is_(None))

        active_policies = list(db.execute(query).scalars().all())

        if not active_policies:
            # No dynamic policy active; return default allowed
            return {
                "allowed": True,
                "decision": "allow",
                "reason_codes": [],
                "matched_rules": [],
                "details": {"message": f"No active dynamic policy for category {category.value}; allowed by default"},
                "latency_ms": 0.0,
            }

        overall_allowed = True
        overall_decision = "allow"
        all_reasons: List[str] = []
        all_matched: List[Any] = []
        combined_details: Dict[str, Any] = {}
        total_latency = 0.0

        for pol in active_policies:
            pkg_path = self.get_policy_package_path(pol.category, pol.code)
            eval_res = self.opa.evaluate(pkg_path, input_data)
            total_latency += eval_res.get("latency_ms", 0.0)

            # Record evaluation log
            log_entry = PolicyEvaluationLog(
                id=uuid.uuid4(),
                policy_id=pol.id,
                version_number=pol.active_version.version_number if pol.active_version else None,
                category=pol.category,
                action=action,
                actor_id=actor.id if actor else None,
                target_type=target_type,
                target_id=target_id,
                decision=eval_res["decision"].upper(),
                reason_codes=eval_res["reason_codes"],
                matched_rules=eval_res.get("matched_rules", []),
                input_context={k: v for k, v in input_data.items() if not k.lower().endswith("password")},
                output_details=eval_res.get("details", {}),
                latency_ms=eval_res.get("latency_ms", 0.0),
            )
            db.add(log_entry)

            if not eval_res["allowed"]:
                overall_allowed = False
                if eval_res["decision"] == "deny":
                    overall_decision = "deny"
                elif overall_decision != "deny" and eval_res["decision"] == "require_review":
                    overall_decision = "require_review"

            all_reasons.extend(eval_res["reason_codes"])
            all_matched.extend(eval_res.get("matched_rules", []))
            combined_details[pol.code] = eval_res.get("details", {})

        db.commit()

        return {
            "allowed": overall_allowed,
            "decision": overall_decision,
            "reason_codes": list(set(all_reasons)),
            "matched_rules": all_matched,
            "details": combined_details,
            "latency_ms": round(total_latency, 2),
        }


# Backwards compatible ReleasePolicyEngine delegating to live OPA and baseline rules
class ReleasePolicyEngine:
    """
    Backwards-compatible wrapper delegating release evaluation to OPA and baseline rules.
    """

    def evaluate_release_approval(
        self,
        db: Session,
        actor: User,
        release_request: ReleaseRequest,
        fdr: FDRInstrument,
    ) -> Dict[str, Any]:
        reasons: List[str] = []
        is_allowed = True

        # Baseline checks
        allowed_roles = {UserRole.APPROVAL_OFFICER.value, UserRole.SYSTEM_ADMIN.value}
        if actor.role not in allowed_roles:
            is_allowed = False
            reasons.append("ROLE_NOT_AUTHORIZED_FOR_APPROVAL")

        if actor.id == release_request.requested_by:
            is_allowed = False
            reasons.append("SELF_APPROVAL_PROHIBITED")

        if release_request.status != ReleaseRequestStatus.UNDER_REVIEW:
            is_allowed = False
            reasons.append(f"INVALID_REQUEST_STATUS_{release_request.status.value}")

        allowed_fdr_statuses = {FDRStatus.ACTIVE, FDRStatus.EXPIRING, FDRStatus.MATURED}
        if fdr.status not in allowed_fdr_statuses:
            is_allowed = False
            reasons.append(f"FDR_STATUS_INELIGIBLE_{fdr.status.value}")

        open_crit_query = (
            select(Discrepancy)
            .where(
                Discrepancy.fdr_id == fdr.id,
                Discrepancy.severity == "CRITICAL",
                Discrepancy.status == DiscrepancyStatus.OPEN,
            )
        )
        open_critical_discrepancies = list(db.execute(open_crit_query).scalars().all())
        if open_critical_discrepancies:
            is_allowed = False
            reasons.append("CRITICAL_DISCREPANCIES_UNRESOLVED")

        if not fdr.documents:
            is_allowed = False
            reasons.append("SUPPORTING_DOCUMENTS_MISSING")

        # Now evaluate dynamic OPA policies for RELEASE_APPROVAL
        opa_input = {
            "actor_id": str(actor.id),
            "actor_role": actor.role,
            "requested_by": str(release_request.requested_by),
            "request_status": release_request.status.value,
            "fdr_id": str(fdr.id),
            "fdr_status": fdr.status.value,
            "fdr_amount": float(fdr.principal_amount),
            "bank_name": fdr.bank_name,
            "open_critical_discrepancies_count": len(open_critical_discrepancies),
            "document_count": len(fdr.documents),
        }

        opa_result = policy_service.evaluate_workflow_policy(
            category=PolicyCategory.RELEASE_APPROVAL,
            action="release_approval",
            input_data=opa_input,
            db=db,
            actor=actor,
            target_type="release_request",
            target_id=str(release_request.id),
            institution_id=fdr.institution_id,
        )

        if not opa_result["allowed"]:
            is_allowed = False
            reasons.extend(opa_result["reason_codes"])

        if is_allowed and not reasons:
            reasons.append("PREREQUISITES_MET")

        return {
            "allowed": is_allowed,
            "decision": "allow" if is_allowed else ("require_review" if opa_result.get("decision") == "require_review" else "deny"),
            "reason_codes": list(set(reasons)),
            "details": {
                "actor_id": str(actor.id),
                "actor_role": actor.role,
                "fdr_id": str(fdr.id),
                "fdr_status": fdr.status.value,
                "request_id": str(release_request.id),
                "open_critical_discrepancies_count": len(open_critical_discrepancies),
                "document_count": len(fdr.documents),
                "opa_details": opa_result.get("details", {}),
            },
        }


policy_service = PolicyService()
policy_engine = ReleasePolicyEngine()
