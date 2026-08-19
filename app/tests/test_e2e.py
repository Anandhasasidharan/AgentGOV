"""E2E integration tests for the full AgentGov workflow.

Uses in-memory SQLite. Run with: pytest app/tests/test_e2e.py -v
"""

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import configure_db, init_db, drop_db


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


@pytest.mark.asyncio
async def test_full_workflow(client):
    """Complete workflow: register -> discover -> generate BOM -> drift check -> risk -> compliance -> report."""

    # 1. Register an agent
    agent_resp = await client.post("/api/v1/agents", json={
        "name": "E2E_TestAgent",
        "version": "1.0.0",
        "framework": "CrewAI",
        "description": "E2E test agent",
        "tool_bindings": [
            {"name": "web_search", "description": "Searches web", "permissions": ["read"]},
            {"name": "file_writer", "description": "Writes files", "permissions": ["read", "write"]},
        ],
    })
    assert agent_resp.status_code == 201
    agent = agent_resp.json()
    agent_id = agent["id"]
    assert agent["name"] == "E2E_TestAgent"

    # 2. List agents and verify
    list_resp = await client.get("/api/v1/agents")
    assert list_resp.status_code == 200
    assert any(a["id"] == agent_id for a in list_resp.json())

    # 3. Generate AIBOM (SPDX + CycloneDX)
    bom_resp = await client.post(f"/api/v1/agents/{agent_id}/bom")
    assert bom_resp.status_code == 201
    bom = bom_resp.json()
    assert "spdx" in bom
    assert "cyclonedx" in bom
    assert bom["spdx"]["type"] == "SpdxDocument"
    assert bom["cyclonedx"]["bomFormat"] == "CycloneDX"

    # 4. Get SPDX AIBOM
    spdx_resp = await client.get(f"/api/v1/agents/{agent_id}/bom?format=spdx")
    assert spdx_resp.status_code == 200
    assert spdx_resp.json()["@context"].startswith("https://spdx.org")

    # 5. Get CycloneDX AIBOM
    cdx_resp = await client.get(f"/api/v1/agents/{agent_id}/bom?format=cyclonedx")
    assert cdx_resp.status_code == 200
    assert cdx_resp.json()["bomFormat"] == "CycloneDX"

    # 6. List BOM versions
    versions_resp = await client.get(f"/api/v1/agents/{agent_id}/bom/versions")
    assert versions_resp.status_code == 200
    assert len(versions_resp.json()) == 1

    # 7. Check drift (should be none initially)
    drift_resp = await client.post(f"/api/v1/drift/check?agent_id={agent_id}")
    assert drift_resp.status_code == 200
    drift_result = drift_resp.json()
    assert len(drift_result) == 1
    assert drift_result[0]["has_drift"] is False

    # 8. Get risk score
    risk_resp = await client.get(f"/api/v1/agents/{agent_id}/risk")
    assert risk_resp.status_code == 200
    risk = risk_resp.json()
    assert "overall" in risk
    assert "tool_risk" in risk
    assert 0 <= risk["overall"] <= 1

    # 9. Get risk summary
    summary_resp = await client.get("/api/v1/risk/summary")
    assert summary_resp.status_code == 200
    assert summary_resp.json()["total_agents_with_bom"] >= 1

    # 10. Evaluate policies
    policy_resp = await client.post(f"/api/v1/policies/evaluate?agent_id={agent_id}")
    assert policy_resp.status_code == 200
    policy_data = policy_resp.json()
    assert "policies" in policy_data
    assert "opa_healthy" in policy_data
    assert isinstance(policy_data["opa_healthy"], bool)

    # 11. Get compliance crosswalk
    compliance_resp = await client.get(f"/api/v1/compliance/{agent_id}")
    assert compliance_resp.status_code == 200
    compliance = compliance_resp.json()
    assert "eu_ai_act" in compliance
    assert "nist_ai_rmf" in compliance
    assert "iso_42001" in compliance
    assert len(compliance["eu_ai_act"]) == 10

    # 12. Generate governance report (JSON)
    report_resp = await client.get("/api/v1/reports/governance?format=json")
    assert report_resp.status_code == 200
    report = report_resp.json()
    assert report["report_type"] == "governance"
    assert len(report["agents"]) >= 1

    # 13. Generate compliance report (JSON)
    comp_report_resp = await client.get(f"/api/v1/reports/compliance?format=json&agent_id={agent_id}")
    assert comp_report_resp.status_code == 200

    # 14. Get dashboard
    dash_resp = await client.get("/api/v1/dashboard")
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["total_agents"] >= 1
    assert "risk_breakdown" in dash
    assert "drift_events" in dash

    # 15. Update agent
    update_resp = await client.put(f"/api/v1/agents/{agent_id}", json={
        "description": "Updated description for E2E test",
    })
    assert update_resp.status_code == 200
    assert update_resp.json()["description"] == "Updated description for E2E test"

    # 16. Delete agent
    delete_resp = await client.delete(f"/api/v1/agents/{agent_id}")
    assert delete_resp.status_code == 204
