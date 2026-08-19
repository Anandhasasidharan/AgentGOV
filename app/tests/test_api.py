"""Tests for the Agent API and BOM generation endpoints.

Uses in-memory SQLite to avoid needing Postgres.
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
async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_create_agent(client):
    payload = {
        "name": "TestAgent",
        "version": "1.0.0",
        "framework": "CrewAI",
        "description": "A test agent",
        "tool_bindings": [
            {"name": "file_reader", "description": "Reads files", "permissions": ["read"]}
        ],
    }
    resp = await client.post("/api/v1/agents", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "TestAgent"
    assert data["framework"] == "CrewAI"
    assert "id" in data
    return data["id"]


@pytest.mark.asyncio
async def test_list_agents(client):
    await test_create_agent(client)
    resp = await client.get("/api/v1/agents")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_agent(client):
    agent_id = await test_create_agent(client)
    resp = await client.get(f"/api/v1/agents/{agent_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == agent_id
    assert data["name"] == "TestAgent"


@pytest.mark.asyncio
async def test_generate_bom(client):
    agent_id = await test_create_agent(client)
    resp = await client.post(f"/api/v1/agents/{agent_id}/bom")
    assert resp.status_code == 201
    data = resp.json()
    assert data["agent_id"] == agent_id
    assert "spdx" in data
    assert "cyclonedx" in data
    assert "bom_id" in data


@pytest.mark.asyncio
async def test_get_latest_bom_spdx(client):
    agent_id = await test_create_agent(client)
    await client.post(f"/api/v1/agents/{agent_id}/bom")
    resp = await client.get(f"/api/v1/agents/{agent_id}/bom?format=spdx")
    assert resp.status_code == 200
    data = resp.json()
    assert data["@context"] == "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"


@pytest.mark.asyncio
async def test_get_latest_bom_cyclonedx(client):
    agent_id = await test_create_agent(client)
    await client.post(f"/api/v1/agents/{agent_id}/bom")
    resp = await client.get(f"/api/v1/agents/{agent_id}/bom?format=cyclonedx")
    assert resp.status_code == 200
    data = resp.json()
    assert data["bomFormat"] == "CycloneDX"


@pytest.mark.asyncio
async def test_get_bom_versions(client):
    agent_id = await test_create_agent(client)
    await client.post(f"/api/v1/agents/{agent_id}/bom")
    await client.post(f"/api/v1/agents/{agent_id}/bom")
    resp = await client.get(f"/api/v1/agents/{agent_id}/bom/versions")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_delete_agent(client):
    agent_id = await test_create_agent(client)
    resp = await client.delete(f"/api/v1/agents/{agent_id}")
    assert resp.status_code == 204
    resp = await client.get(f"/api/v1/agents/{agent_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_agent_not_found(client):
    resp = await client.get("/api/v1/agents/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_bom_not_found(client):
    agent_id = await test_create_agent(client)
    resp = await client.get(f"/api/v1/agents/{agent_id}/bom?format=spdx")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_evaluate_opa_down_fallback(client, monkeypatch):
    """OPA must never be a hard dependency: when it's unreachable, the evaluate
    endpoint degrades to a well-formed response with opa_healthy=False.

    This intentionally does NOT set AGENTGOV_OPA_HOST — it points the engine at
    a dead port so the smoke test is deterministic even on a dev box where OPA
    happens to be running.
    """
    from app.config import settings
    from app.services.policy_engine import policy_engine

    monkeypatch.setattr(settings, "opa_host", "127.0.0.1")
    monkeypatch.setattr(settings, "opa_port", 59999)
    policy_engine._client = None

    agent_id = await test_create_agent(client)
    await client.post(f"/api/v1/agents/{agent_id}/bom")
    resp = await client.post(f"/api/v1/policies/evaluate?agent_id={agent_id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["opa_healthy"] is False, "opa_healthy must be False when OPA is down"
    assert data["policies"][0]["passed"] is False, "Fallback must fail closed (deny)"
    assert "detail" in data["policies"][0]
    policy_engine._client = None
