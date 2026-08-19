"""Policy evaluation and CRUD API endpoints."""

import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.models.bom_record import BOMRecord
from app.models.policy_result import PolicyResult
from app.services.policy_engine import policy_engine
from app.services.risk_scorer import compute_risk

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])

POLICIES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "policies")


def _bom_age_hours(bom: BOMRecord) -> int:
    """Age of the newest BOM in hours (truncated, minimum 0)."""
    generated = bom.generated_at
    if generated.tzinfo is None:
        generated = generated.replace(tzinfo=timezone.utc)
    return max(0, int((datetime.now(timezone.utc) - generated).total_seconds() // 3600))


def _risk_tier(canonical: dict) -> str:
    """Map the risk score to a tier string the Rego policies understand.

    An empty canonical (no BOM exists) means risk is *unknown*: fail closed
    and treat it as high tier so the org's Rego decides (the current policy
    denies agents without a fresh BOM), rather than scoring "low" by absence
    of data and silently auto-allowing.
    """
    if not canonical:
        return "high"
    score = compute_risk(canonical).overall
    if score >= 0.7:
        return "high"
    if score >= 0.4:
        return "medium"
    return "low"


class PolicyCreate(BaseModel):
    name: str
    content: str


class PolicyUpdate(BaseModel):
    content: str


@router.get("/files")
async def list_policy_files():
    """List available Rego policy files on disk."""
    if not os.path.isdir(POLICIES_DIR):
        return []
    files = []
    for f in sorted(os.listdir(POLICIES_DIR)):
        if f.endswith(".rego"):
            path = os.path.join(POLICIES_DIR, f)
            with open(path) as fh:
                files.append({"name": f, "size": len(fh.read()), "path": path})
    return files


@router.post("/files")
async def create_policy_file(data: PolicyCreate):
    """Create a new Rego policy file on disk."""
    if not data.name.endswith(".rego"):
        data.name += ".rego"
    path = os.path.join(POLICIES_DIR, data.name)
    if os.path.exists(path):
        raise HTTPException(status_code=409, detail=f"Policy '{data.name}' already exists")
    with open(path, "w") as f:
        f.write(data.content)
    return {"name": data.name, "path": path, "status": "created"}


@router.put("/files/{name}")
async def update_policy_file(name: str, data: PolicyUpdate):
    """Update an existing Rego policy file."""
    if not name.endswith(".rego"):
        name += ".rego"
    path = os.path.join(POLICIES_DIR, name)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")
    with open(path, "w") as f:
        f.write(data.content)
    return {"name": name, "status": "updated"}


@router.post("/evaluate")
async def evaluate_policies(
    agent_id: str,
    approved: bool = True,
    has_privacy_review: bool = True,
    db: AsyncSession = Depends(get_db),
):
    """Evaluate all policies against an agent's latest AIBOM."""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    bom_result = await db.execute(
        select(BOMRecord)
        .where(BOMRecord.agent_id == agent_id)
        .order_by(BOMRecord.version.desc())
        .limit(1)
    )
    bom = bom_result.scalar_one_or_none()

    # "No BOM" is a policy question (does the org's Rego allow an agent without
    # a BOM to operate?), not an API-level hard stop. We always evaluate against
    # OPA so the decision comes from policy, not from an HTTP 404 shortcut.
    canonical = (bom.canonical_json or {}) if bom else {}
    input_data = {
        "bom_exists": bom is not None,
        "bom_age_hours": _bom_age_hours(bom) if bom else 999999,
        "risk_tier": _risk_tier(canonical),
        "agent_name": agent.name,
        "tool_bindings": canonical.get("tool_bindings", []),
        "use_sensitive_personal_information": (canonical.get("model") or {}).get(
            "use_sensitive_personal_information", "no"
        ),
        "has_privacy_review": has_privacy_review,
        "approved": approved,
    }

    result_data = await policy_engine.evaluate_allow(input_data)

    passed = False
    if isinstance(result_data, dict):
        passed = result_data.get("result", False) or not result_data.get("fallback", True)

    # Surface deny-rule violations so a reviewer sees *why* access was
    # denied. This costs 2 extra OPA calls per /evaluate; acceptable for
    # reviewer visibility, but could be collapsed into a single query
    # (POST /v1/data on the whole agentgov package) if latency ever matters.
    deny_shell = await policy_engine.evaluate("agentgov", "deny_shell_access", input_data)
    deny_sensitive = await policy_engine.evaluate(
        "agentgov", "deny_sensitive_data_exposure", input_data
    )

    violations = []
    if isinstance(deny_shell, dict) and deny_shell.get("result"):
        violations.extend(deny_shell["result"])
    if isinstance(deny_sensitive, dict) and deny_sensitive.get("result"):
        violations.extend(deny_sensitive["result"])

    policy_result = PolicyResult(
        agent_id=agent_id,
        bom_id=bom.id if bom else None,
        policy_name="aibom_policies/allow",
        passed=passed,
        detail=str(result_data.get("result", result_data)),
    )
    db.add(policy_result)
    await db.commit()
    await db.refresh(policy_result)

    return {
        "agent_id": agent_id,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "risk_tier": input_data["risk_tier"],
        "bom_exists": bom is not None,
        "violations": violations,
        "policies": [
            {
                "policy_name": "aibom_policies/allow",
                "passed": passed,
                "detail": policy_result.detail,
                "id": policy_result.id,
            }
        ],
        "opa_healthy": not result_data.get("fallback", False),
    }


@router.get("")
async def list_policy_results(
    agent_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(PolicyResult).order_by(PolicyResult.evaluated_at.desc()).limit(100)
    if agent_id:
        stmt = stmt.where(PolicyResult.agent_id == agent_id)
    result = await db.execute(stmt)
    return result.scalars().all()
