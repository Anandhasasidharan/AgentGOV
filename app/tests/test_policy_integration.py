"""OPA policy integration tests — requires OPA to be running.

Usage:
    docker compose up -d opa
    AGENTGOV_OPA_HOST=localhost AGENTGOV_OPA_PORT=8181 pytest app/tests/test_policy_integration.py -v
"""

import os

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import configure_db, init_db, drop_db
from app.models.bom_record import BOMRecord
from app.schemas.bom import ModelInfo, ToolBinding
from app.services.bom_generator import build_canonical, to_spdx, to_cyclonedx
from app.services.policy_engine import policy_engine

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def setup_db():
    configure_db("sqlite+aiosqlite://")
    await init_db()
    yield
    await drop_db()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


opa_available = pytest.mark.skipif(
    not os.environ.get("AGENTGOV_OPA_HOST"),
    reason="OPA not configured — set AGENTGOV_OPA_HOST to enable",
)


async def _seed_bom(
    agent_id: str,
    agent_name: str,
    *,
    model: ModelInfo | None = None,
    age_days: int = 0,
    version: int = 1,
    tool_bindings: list[ToolBinding] | None = None,
):
    """Insert a BOMRecord directly so the test controls the canonical content
    (the public BOM API only carries agent-level fields) and the BOM age
    (backdating generated_at lets us exercise the stale-BOM policy branches
    that a fresh API-generated BOM never reaches)."""
    if tool_bindings is None:
        tool_bindings = [
            ToolBinding(name="shell_execute", permissions=["read", "write", "execute"]),
            ToolBinding(name="shell_exec", permissions=["execute"]),
        ]
    canonical = build_canonical(
        agent_id=agent_id,
        agent_name=agent_name,
        agent_version="1.0.0",
        framework="AutoGen",
        description="production security critical agent",
        tool_bindings=tool_bindings,
        model=model,
    )
    from datetime import datetime, timedelta, timezone
    record = BOMRecord(
        agent_id=agent_id,
        version=version,
        spdx_json=to_spdx(canonical),
        cyclonedx_json=to_cyclonedx(canonical),
        canonical_json=canonical.model_dump(mode="json"),
        generated_at=datetime.now(timezone.utc) - timedelta(days=age_days),
    )
    import app.database as database
    async with database.async_session() as session:
        session.add(record)
        await session.commit()


@opa_available
async def test_opa_healthy():
    healthy = await policy_engine.health()
    assert healthy, "OPA is not reachable — start it with `docker compose up -d opa`"


@opa_available
async def test_evaluate_allow_low_risk(client):
    agent_resp = await client.post("/api/v1/agents", json={
        "name": "LowRiskAgent",
        "version": "1.0.0",
        "framework": "CrewAI",
        "description": "Low-risk test agent",
        "tool_bindings": [
            {"name": "web_search", "description": "Searches web", "permissions": ["read"]},
        ],
    })
    assert agent_resp.status_code == 201
    agent_id = agent_resp.json()["id"]

    await client.post(f"/api/v1/agents/{agent_id}/bom")
    policy_resp = await client.post(f"/api/v1/policies/evaluate?agent_id={agent_id}")
    assert policy_resp.status_code == 200
    data = policy_resp.json()

    assert data["opa_healthy"] is True, "OPA should be reachable"
    assert len(data["policies"]) >= 1
    assert data["policies"][0]["passed"] is True, "Low-risk agent should be allowed"


@opa_available
async def test_evaluate_deny_no_bom(client):
    agent_resp = await client.post("/api/v1/agents", json={
        "name": "NoBOMAgent",
        "version": "1.0.0",
        "framework": "LangGraph",
        "description": "Agent with no BOM",
        "tool_bindings": [],
    })
    assert agent_resp.status_code == 201
    agent_id = agent_resp.json()["id"]

    policy_resp = await client.post(f"/api/v1/policies/evaluate?agent_id={agent_id}")
    assert policy_resp.status_code == 200
    data = policy_resp.json()

    assert data["opa_healthy"] is True
    assert data["policies"][0]["passed"] is False, "Agent without BOM should be denied"


@opa_available
async def test_high_risk_requires_approval_and_fresh_bom(client):
    """A demonstrably high-risk agent must hit the `high` tier branch.

    The policy's branch 1 ("AIBOM must exist and be current", < 30 days) allows
    any agent with a fresh BOM, so the tier branches are only decisive when the
    BOM is stale or missing. To exercise the high branch we seed a backdated
    BOM (60 days old): the high tier requires `approved` AND a BOM under 7 days,
    while the medium tier would only require `approved` (no age check). If the
    risk tier leaked to "medium" here, the medium branch would wrongly allow a
    stale-BOM approved agent — this test proves it stays on the high branch.
    """
    agent_resp = await client.post("/api/v1/agents", json={
        "name": "HighRiskAgent",
        "version": "1.0.0",
        "framework": "AutoGen",
        "description": "production security critical agent",
        "tool_bindings": [
            {"name": "shell_execute", "description": "Runs shell", "permissions": ["read", "write", "execute"]},
            {"name": "shell_exec", "description": "Executes", "permissions": ["execute"]},
        ],
    })
    assert agent_resp.status_code == 201
    agent_id = agent_resp.json()["id"]

    await _seed_bom(
        agent_id,
        "HighRiskAgent",
        model=ModelInfo(
            name="highrisk-model",
            version="1.0",
            type_of_model="llm",
            safety_risk_assessment="high",
            autonomy_type="fullAutonomous",
            use_sensitive_personal_information="yes",
        ),
        age_days=60,
    )

    denied_resp = await client.post(
        f"/api/v1/policies/evaluate?agent_id={agent_id}&approved=false"
    )
    assert denied_resp.status_code == 200
    denied = denied_resp.json()
    assert denied["opa_healthy"] is True
    assert denied["risk_tier"] == "high", "High-risk agent should be tier high, not medium"
    assert denied["policies"][0]["passed"] is False, (
        "High-risk agent with stale BOM and no approval should be denied by the high-tier branch"
    )

    # High tier also requires a BOM under 7 days: approval alone must NOT
    # allow a stale BOM (medium tier would allow this — proving tier correctness).
    approved_stale = await client.post(
        f"/api/v1/policies/evaluate?agent_id={agent_id}&approved=true"
    )
    assert approved_stale.status_code == 200
    data = approved_stale.json()
    assert data["risk_tier"] == "high"
    assert data["policies"][0]["passed"] is False, (
        "High-risk agent with a 60-day-old BOM must be denied even when approved — "
        "the high branch requires a BOM under 7 days"
    )

    # Same agent, fresh BOM + approval → allowed by the high branch.
    # NOTE: the seeded tools must NOT include shell_execute — since Stage 5,
    # deny_shell_access is a hard block on allow, so the previous profile
    # (shell_execute + shell_exec) is correctly vetoed even with approval.
    await _seed_bom(
        agent_id,
        "HighRiskAgent",
        model=ModelInfo(
            name="highrisk-model",
            version="1.0",
            type_of_model="llm",
            safety_risk_assessment="high",
            autonomy_type="fullAutonomous",
            use_sensitive_personal_information="yes",
        ),
        tool_bindings=[
            ToolBinding(name="shell_exec", permissions=["execute"]),
            ToolBinding(name="sql_executor", permissions=["read"]),
        ],
        age_days=0,
        version=2,
    )
    allowed_resp = await client.post(
        f"/api/v1/policies/evaluate?agent_id={agent_id}&approved=true"
    )
    assert allowed_resp.status_code == 200
    allowed = allowed_resp.json()
    assert allowed["opa_healthy"] is True
    assert allowed["risk_tier"] == "high"
    assert allowed["policies"][0]["passed"] is True, (
        "High-risk agent with approval + fresh BOM should be allowed"
    )


@opa_available
async def test_deny_rules_veto_allow_even_with_fresh_bom(client):
    """A fresh BOM alone must not bypass deny_shell_access or
    deny_sensitive_data_exposure. Before Stage 5.1 this scenario passed
    incorrectly (branch 1 of `allow` granted access without checking either
    deny rule or the risk tier) — verified live against real OPA prior to
    this fix. This test locks in that the veto now applies.
    """
    agent_resp = await client.post("/api/v1/agents", json={
        "name": "SketchyFreshBomAgent",
        "version": "1.0.0",
        "framework": "AutoGen",
        "description": "high-risk agent trying to ride in on a fresh BOM",
        "tool_bindings": [
            {"name": "shell_execute", "description": "Runs shell", "permissions": ["execute"]},
        ],
    })
    assert agent_resp.status_code == 201
    agent_id = agent_resp.json()["id"]

    # Fresh BOM (age_days=0), high risk profile, NOT approved, no privacy review.
    await _seed_bom(
        agent_id,
        "SketchyFreshBomAgent",
        model=ModelInfo(
            name="sketchy-model",
            version="1.0",
            type_of_model="llm",
            safety_risk_assessment="high",
            autonomy_type="fullAutonomous",
            use_sensitive_personal_information="yes",
        ),
        age_days=0,
    )

    resp = await client.post(
        f"/api/v1/policies/evaluate?agent_id={agent_id}&approved=false&has_privacy_review=false"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["opa_healthy"] is True
    assert data["risk_tier"] == "high"
    assert data["policies"][0]["passed"] is False, (
        "A fresh BOM must not bypass deny_shell_access / "
        "deny_sensitive_data_exposure — these are hard blocks on allow, "
        "not advisory-only signals (see policies/aibom_policies.rego "
        "no_violations check)."
    )
    assert any(
        "shell_execute" in v for v in data["violations"]
    ), f"Expected shell-access violation, got {data['violations']}"
