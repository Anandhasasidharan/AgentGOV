"""Policy engine service — OPA integration for policy evaluation."""

import logging

from app.config import settings

logger = logging.getLogger(__name__)


class PolicyEngine:
    """Async OPA client wrapper for policy evaluation."""

    def __init__(self):
        self._client = None

    async def _get_client(self):
        if self._client is None:
            from opa_client.opa import OpaClient
            self._client = OpaClient(
                host=settings.opa_host,
                port=settings.opa_port,
            )
        return self._client

    async def evaluate(self, package_path: str, rule: str, input_data: dict) -> dict:
        """Evaluate a policy rule against input data."""
        try:
            client = await self._get_client()
            result = client.query_rule(
                input_data=input_data,
                package_path=package_path,
                rule_name=rule,
            )
            if result is None:
                return {"result": False, "fallback": True, "error": "OPA returned None"}
            return result
        except Exception as e:
            logger.warning(f"OPA evaluation failed (is OPA running?): {e}")
            return {"result": False, "fallback": True, "error": str(e)}

    async def evaluate_allow(self, input_data: dict) -> dict:
        """Check if an agent action is allowed."""
        return await self.evaluate("agentgov", "allow", input_data)

    async def evaluate_risk_tier(self, input_data: dict) -> dict:
        """Get risk tier classification."""
        return await self.evaluate("agentgov.risk", "risk_tier", input_data)

    async def health(self) -> bool:
        """Check if OPA is reachable."""
        try:
            client = await self._get_client()
            return True
        except Exception:
            return False


policy_engine = PolicyEngine()
