"""Agent discovery API endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.services.discovery import (
    discover_ci_cd_pipeline,
    ingest_a2a_agent_card,
    ingest_agentiam_registry,
)
from app.schemas.agent import AgentResponse

router = APIRouter(prefix="/api/v1/discovery", tags=["discovery"])


@router.post("/scan", response_model=list[AgentResponse])
async def scan_pipeline(
    source_path: str = ".",
    db: AsyncSession = Depends(get_db),
):
    """Discover agents from a CI/CD pipeline scan (cdxgen)."""
    agents = await discover_ci_cd_pipeline(source_path)
    created = []
    for data in agents:
        agent = Agent(
            name=data.name,
            version=data.version,
            framework=data.framework,
            description=data.description,
            tool_bindings=[m.model_dump() for m in data.tool_bindings],
            delegation_relationships=[m.model_dump() for m in data.delegation_relationships],
        )
        db.add(agent)
        created.append(agent)
    await db.commit()
    for agent in created:
        await db.refresh(agent)
    return created


@router.post("/a2a", response_model=AgentResponse)
async def ingest_a2a(card: dict, db: AsyncSession = Depends(get_db)):
    """Ingest an A2A Agent Card."""
    data = await ingest_a2a_agent_card(card)
    agent = Agent(
        name=data.name,
        version=data.version,
        framework=data.framework,
        description=data.description,
        tool_bindings=[m.model_dump() for m in data.tool_bindings],
        delegation_relationships=[m.model_dump() for m in data.delegation_relationships],
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.post("/agentiam", response_model=list[AgentResponse])
async def ingest_agentiam(db: AsyncSession = Depends(get_db)):
    """Pull agents from AgentIAM registry."""
    agents = await ingest_agentiam_registry()
    created = []
    for data in agents:
        agent = Agent(
            name=data.name,
            version=data.version,
            framework=data.framework,
            description=data.description,
            tool_bindings=[m.model_dump() for m in data.tool_bindings],
            delegation_relationships=[m.model_dump() for m in data.delegation_relationships],
        )
        db.add(agent)
        created.append(agent)
    await db.commit()
    for agent in created:
        await db.refresh(agent)
    return created
