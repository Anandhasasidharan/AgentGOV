"""Agent discovery services — CI/CD pipeline scan, A2A Agent Card ingestion, AgentIAM bridge."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.schemas.agent import AgentCreate
from app.schemas.bom import ModelInfo, DatasetInfo, ToolBinding

logger = logging.getLogger(__name__)


async def discover_ci_cd_pipeline(source_path: str) -> list[AgentCreate]:
    """Discover agents from a CI/CD pipeline using cdxgen.

    Calls cdxgen via HTTP (or subprocess fallback), parses output,
    and maps discovered ML components to AgentCreate objects.
    """
    if not settings.cdxgen_enabled:
        logger.warning("cdxgen discovery disabled — set AGENTGOV_CDXGEN_ENABLED=true")
        return []

    try:
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{settings.cdxgen_url}/aibom",
                json={"path": source_path},
                timeout=60,
            )
            resp.raise_for_status()
            bom_data = resp.json()
    except Exception as e:
        logger.error(f"cdxgen HTTP call failed: {e}")
        return []

    agents = _parse_cdxgen_output(bom_data)
    return agents


def _parse_cdxgen_output(bom_data: dict) -> list[AgentCreate]:
    """Parse cdxgen output into AgentCreate objects."""
    agents = []
    for component in bom_data.get("components", []):
        if component.get("type") != "machine-learning-model":
            continue

        tool_bindings = []
        for tool in component.get("evidence", {}).get("tools", []):
            tool_bindings.append(ToolBinding(
                name=tool.get("name", "unknown"),
                description=tool.get("description", ""),
            ))

        agents.append(AgentCreate(
            name=component.get("name", "discovered-agent"),
            version=component.get("version", "1.0.0"),
            framework="discovered",
            description=component.get("description", ""),
            tool_bindings=tool_bindings,
        ))
    return agents


async def ingest_a2a_agent_card(card_json: dict) -> AgentCreate:
    """Parse an A2A Agent Card into an AgentCreate.

    A2A Agent Card format (Google's Agent-to-Agent protocol):
    {
      "agent": {
        "name": "...",
        "description": "...",
        "url": "...",
        "version": "...",
        "capabilities": [{"name": "...", "description": "..."}],
        "authentication": {...}
      }
    }
    """
    agent_data = card_json.get("agent", card_json)

    tool_bindings = []
    for cap in agent_data.get("capabilities", []):
        tool_bindings.append(ToolBinding(
            name=cap.get("name", "unknown-capability"),
            description=cap.get("description", ""),
        ))

    return AgentCreate(
        name=agent_data.get("name", "a2a-agent"),
        version=agent_data.get("version", "1.0.0"),
        description=agent_data.get("description", ""),
        tool_bindings=tool_bindings,
    )


async def ingest_agentiam_registry() -> list[AgentCreate]:
    """Pull agents from AgentIAM if configured."""
    if not settings.agentiam_url:
        logger.warning("AgentIAM URL not configured — skipping")
        return []

    try:
        import httpx
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{settings.agentiam_url}/api/v1/agents",
                timeout=30,
            )
            resp.raise_for_status()
            agents_data = resp.json()
    except Exception as e:
        logger.error(f"AgentIAM fetch failed: {e}")
        return []

    agents = []
    for item in agents_data if isinstance(agents_data, list) else agents_data.get("items", []):
        tool_bindings = []
        for tb in item.get("tool_bindings", []):
            tool_bindings.append(ToolBinding(
                name=tb.get("name", "unknown"),
                description=tb.get("description", ""),
                permissions=tb.get("permissions", []),
            ))

        agents.append(AgentCreate(
            name=item.get("name", "agentiam-agent"),
            version=item.get("version", "1.0.0"),
            framework=item.get("framework"),
            description=item.get("description"),
            tool_bindings=tool_bindings,
        ))
    return agents
