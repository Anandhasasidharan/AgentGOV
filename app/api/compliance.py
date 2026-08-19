"""Policy and compliance API endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.models.bom_record import BOMRecord
from app.schemas.compliance import ComplianceCrosswalkResponse
from app.services.compliance import generate_crosswalk

router = APIRouter(prefix="/api/v1", tags=["compliance"])


@router.get("/compliance/{agent_id}", response_model=ComplianceCrosswalkResponse)
async def get_compliance(agent_id: str, db: AsyncSession = Depends(get_db)):
    """Get compliance crosswalk for an agent's latest AIBOM."""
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
    if not bom:
        raise HTTPException(status_code=404, detail="No AIBOM found for this agent")

    return generate_crosswalk(agent_id, bom.id, bom.canonical_json)


@router.post("/compliance/{agent_id}/generate", response_model=ComplianceCrosswalkResponse)
async def generate_compliance(agent_id: str, db: AsyncSession = Depends(get_db)):
    """(Re)generate compliance crosswalk for an agent."""
    return await get_compliance(agent_id, db)
