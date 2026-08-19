"""Drift detection and risk scoring API endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.models.bom_record import BOMRecord
from app.models.drift_event import DriftEvent
from app.schemas.drift import DriftEventResponse, DriftCheckResponse, DriftChange
from app.services.drift_detector import detect_drift
from app.services.risk_scorer import compute_risk

router = APIRouter(prefix="/api/v1", tags=["drift"])


@router.post("/drift/check", response_model=list[DriftCheckResponse])
async def check_drift(
    agent_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Check all agents (or a specific agent) for drift from last AIBOM."""
    stmt = select(Agent)
    if agent_id:
        stmt = stmt.where(Agent.id == agent_id)
    result = await db.execute(stmt)
    agents = result.scalars().all()

    responses = []
    for agent in agents:
        # Get latest BOM
        bom_result = await db.execute(
            select(BOMRecord)
            .where(BOMRecord.agent_id == agent.id)
            .order_by(BOMRecord.version.desc())
            .limit(1)
        )
        last_bom = bom_result.scalar_one_or_none()
        if not last_bom:
            responses.append(DriftCheckResponse(
                agent_id=agent.id,
                has_drift=False,
                changes=[],
            ))
            continue

        current_config = {
            "tool_bindings": agent.tool_bindings or [],
            "framework": agent.framework,
            "delegation_relationships": agent.delegation_relationships or [],
            "model": last_bom.canonical_json.get("model"),
            "datasets": last_bom.canonical_json.get("datasets", []),
        }

        changes = detect_drift(current_config, last_bom.canonical_json)

        if changes:
            event = DriftEvent(
                agent_id=agent.id,
                bom_id=last_bom.id,
                changes=[c.model_dump() for c in changes],
            )
            db.add(event)
            await db.commit()
            await db.refresh(event)
            responses.append(DriftCheckResponse(
                agent_id=agent.id,
                has_drift=True,
                drift_event_id=event.id,
                changes=changes,
            ))
        else:
            responses.append(DriftCheckResponse(
                agent_id=agent.id,
                has_drift=False,
                changes=[],
            ))

    return responses


@router.get("/drift/events", response_model=list[DriftEventResponse])
async def list_drift_events(
    agent_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(DriftEvent).order_by(DriftEvent.detected_at.desc())
    if agent_id:
        stmt = stmt.where(DriftEvent.agent_id == agent_id)
    result = await db.execute(stmt)
    events = result.scalars().all()
    return events


@router.get("/drift/events/{event_id}", response_model=DriftEventResponse)
async def get_drift_event(event_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DriftEvent).where(DriftEvent.id == event_id))
    event = result.scalar_one_or_none()
    if not event:
        raise HTTPException(status_code=404, detail="Drift event not found")
    return event


@router.get("/agents/{agent_id}/risk")
async def get_agent_risk(agent_id: str, db: AsyncSession = Depends(get_db)):
    """Get risk score computed from an agent's latest AIBOM."""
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
    last_bom = bom_result.scalar_one_or_none()
    if not last_bom:
        raise HTTPException(status_code=404, detail="No AIBOM found for this agent")

    risk = compute_risk(last_bom.canonical_json)
    return {
        "agent_id": agent_id,
        "bom_id": last_bom.id,
        **risk.__dict__,
    }


@router.get("/risk/summary")
async def get_risk_summary(db: AsyncSession = Depends(get_db)):
    """Aggregate risk overview across all agents."""
    result = await db.execute(select(Agent))
    agents = result.scalars().all()

    high_risk = 0
    medium_risk = 0
    low_risk = 0
    total = 0
    scores = []

    for agent in agents:
        bom_result = await db.execute(
            select(BOMRecord)
            .where(BOMRecord.agent_id == agent.id)
            .order_by(BOMRecord.version.desc())
            .limit(1)
        )
        bom = bom_result.scalar_one_or_none()
        if not bom:
            continue

        risk = compute_risk(bom.canonical_json)
        total += 1
        scores.append({
            "agent_id": agent.id,
            "agent_name": agent.name,
            "overall_risk": risk.overall,
        })

        if risk.overall >= 0.7:
            high_risk += 1
        elif risk.overall >= 0.4:
            medium_risk += 1
        else:
            low_risk += 1

    return {
        "total_agents_with_bom": total,
        "high_risk": high_risk,
        "medium_risk": medium_risk,
        "low_risk": low_risk,
        "scores": scores,
    }
