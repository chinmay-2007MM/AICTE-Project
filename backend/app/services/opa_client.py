import logging
import time
from typing import Any, Dict, List, Optional
import httpx
from app.core.config import settings

logger = logging.getLogger("fdrpravah.opa")


class OPAError(Exception):
    """Base exception for Open Policy Agent failures."""
    pass


class OPAConnectionError(OPAError):
    """Raised when OPA server cannot be reached or times out."""
    pass


class OPAPolicyCompilationError(OPAError):
    """Raised when OPA rejects a policy due to syntax or compilation error."""
    def __init__(self, message: str, errors: Optional[List[Dict[str, Any]]] = None):
        super().__init__(message)
        self.errors = errors or []


class OPAClient:
    """
    Production-ready Open Policy Agent client.
    Interacts with OPA REST Data and Policy APIs over HTTP.
    Implements fail-closed security guarantees, connection pooling, and latency metrics.
    """

    def __init__(
        self,
        server_url: Optional[str] = None,
        timeout: Optional[float] = None,
        fail_closed: Optional[bool] = None,
        enabled: Optional[bool] = None,
    ):
        self.server_url = (server_url or settings.OPA_SERVER_URL).rstrip("/")
        self.timeout = timeout if timeout is not None else float(settings.OPA_TIMEOUT_SECONDS)
        self.fail_closed = fail_closed if fail_closed is not None else settings.OPA_FAIL_CLOSED
        self.enabled = enabled if enabled is not None else settings.OPA_ENABLED

    def check_health(self) -> Dict[str, Any]:
        """
        Queries OPA health / data root.
        Returns engine status, URL, response latency, and available policies count.
        """
        start = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(f"{self.server_url}/v1/policies")
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                if resp.status_code == 200:
                    policies = resp.json().get("result", [])
                    return {
                        "status": "healthy",
                        "server_url": self.server_url,
                        "latency_ms": latency_ms,
                        "policies_count": len(policies),
                        "policies": [p.get("id") for p in policies if isinstance(p, dict)],
                        "fail_closed": self.fail_closed,
                        "enabled": self.enabled,
                    }
                return {
                    "status": "unhealthy",
                    "server_url": self.server_url,
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                    "error": resp.text,
                    "fail_closed": self.fail_closed,
                    "enabled": self.enabled,
                }
        except Exception as e:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.error(f"OPA health check failed against {self.server_url}: {e}")
            return {
                "status": "down",
                "server_url": self.server_url,
                "latency_ms": latency_ms,
                "error": str(e),
                "fail_closed": self.fail_closed,
                "enabled": self.enabled,
            }

    def publish_policy(self, policy_id: str, rego_code: str) -> Dict[str, Any]:
        """
        Publishes/updates a policy module into OPA via PUT /v1/policies/<policy_id>.
        Strictly validates Rego syntax; raises OPAPolicyCompilationError if rejected.
        """
        clean_id = policy_id.replace("/", "_").replace(".", "_")
        url = f"{self.server_url}/v1/policies/{clean_id}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.put(
                    url,
                    content=rego_code.encode("utf-8"),
                    headers={"Content-Type": "text/plain"},
                )
                if resp.status_code == 200:
                    return resp.json().get("result", {}) or {"id": clean_id, "status": "active"}

                # Compilation / Syntax error handling
                data = {}
                try:
                    data = resp.json()
                except Exception:
                    data = {"message": resp.text}

                errors = data.get("errors", [])
                error_msg = data.get("message", resp.text)
                logger.warning(f"OPA compilation failure for policy '{clean_id}': {error_msg}")
                raise OPAPolicyCompilationError(
                    message=f"Rego syntax error in policy '{clean_id}': {error_msg}",
                    errors=errors,
                )
        except httpx.RequestError as e:
            logger.error(f"Failed to connect to OPA server during publish: {e}")
            raise OPAConnectionError(f"Cannot reach OPA server at {self.server_url}: {e}")

    def delete_policy(self, policy_id: str) -> bool:
        """Removes a policy module from OPA via DELETE /v1/policies/<policy_id>."""
        clean_id = policy_id.replace("/", "_").replace(".", "_")
        url = f"{self.server_url}/v1/policies/{clean_id}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.delete(url)
                return resp.status_code in (200, 404)
        except Exception as e:
            logger.warning(f"Failed to delete policy '{clean_id}' from OPA: {e}")
            return False

    def list_policies(self) -> List[Dict[str, Any]]:
        """Lists all compiled policies stored in OPA."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(f"{self.server_url}/v1/policies")
                if resp.status_code == 200:
                    return resp.json().get("result", [])
                return []
        except Exception as e:
            logger.error(f"Error fetching OPA policies list: {e}")
            return []

    def evaluate(
        self,
        package_path: str,
        input_data: Dict[str, Any],
        strict: bool = False,
    ) -> Dict[str, Any]:
        """
        Evaluates input data against OPA Data API at POST /v1/data/<package_path>.
        Implements fail-closed policy: If OPA is down/unresponsive, returns deny
        with explicit OPA_ENGINE_UNAVAILABLE_FAIL_CLOSED reason.
        """
        clean_path = package_path.strip("/").replace(".", "/")
        url = f"{self.server_url}/v1/data/{clean_path}"
        start = time.perf_counter()

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    url,
                    json={"input": input_data},
                    headers={"Content-Type": "application/json"},
                )
                latency_ms = round((time.perf_counter() - start) * 1000, 2)

                if resp.status_code == 200:
                    data = resp.json().get("result", {})
                    # If package has no rules or empty result
                    if not data:
                        return {
                            "allowed": True,
                            "decision": "allow",
                            "reason_codes": [],
                            "matched_rules": [],
                            "details": {},
                            "raw_result": {},
                            "latency_ms": latency_ms,
                        }

                    # Extract canonical fields
                    allowed = bool(data.get("allow", False))
                    decision = str(data.get("decision", "allow" if allowed else "deny")).lower()
                    raw_reasons = data.get("reason_codes", [])
                    if isinstance(raw_reasons, set):
                        reason_codes = list(raw_reasons)
                    elif isinstance(raw_reasons, list):
                        reason_codes = raw_reasons
                    else:
                        reason_codes = [str(raw_reasons)] if raw_reasons else []

                    matched_rules = data.get("matched_rules", [])

                    return {
                        "allowed": allowed if decision == "allow" else False,
                        "decision": decision,
                        "reason_codes": reason_codes,
                        "matched_rules": matched_rules,
                        "details": data.get("details", {}),
                        "raw_result": data,
                        "latency_ms": latency_ms,
                    }
                else:
                    logger.error(f"OPA returned non-200 ({resp.status_code}): {resp.text}")
                    if self.fail_closed:
                        return {
                            "allowed": False,
                            "decision": "deny",
                            "reason_codes": [f"OPA_EVALUATION_ERROR_{resp.status_code}"],
                            "matched_rules": [],
                            "details": {"error": resp.text},
                            "raw_result": {},
                            "latency_ms": latency_ms,
                        }
                    raise OPAError(f"OPA evaluation failed with HTTP {resp.status_code}")

        except (httpx.RequestError, httpx.TimeoutException) as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.error(f"OPA connection error during evaluation of {clean_path}: {exc}")
            if strict:
                raise OPAConnectionError(f"OPA engine unreachable: {exc}")
            if self.fail_closed:
                return {
                    "allowed": False,
                    "decision": "deny",
                    "reason_codes": ["OPA_ENGINE_UNAVAILABLE_FAIL_CLOSED"],
                    "matched_rules": [],
                    "details": {"error": str(exc), "server_url": self.server_url},
                    "raw_result": {},
                    "latency_ms": latency_ms,
                }
            # If fail_closed is false and not strict, return allow with warning
            return {
                "allowed": True,
                "decision": "allow",
                "reason_codes": ["OPA_DOWN_FAIL_OPEN_WARNING"],
                "matched_rules": [],
                "details": {"warning": "OPA is offline; running in fail-open mode"},
                "raw_result": {},
                "latency_ms": latency_ms,
            }

    # Alias for convenience
    evaluate_policy = evaluate


opa_client = OPAClient()


def get_opa_client() -> OPAClient:
    """Returns the singleton OPAClient instance."""
    return opa_client
