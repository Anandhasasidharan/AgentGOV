from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.models.bom_record import BOMRecord
from app.schemas.bom import BOMGenerateResponse, BOMVersion
from app.schemas.agent import ToolBinding
from app.schemas.bom import ModelInfo, DatasetInfo
from app.services.bom_generator import to_spdx, to_cyclonedx, build_canonical

router = APIRouter(prefix="/api/v1/agents", tags=["bom"])


@router.post("/{agent_id}/bom", response_model=BOMGenerateResponse, status_code=201)
async def generate_bom(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    tool_bindings = [
        ToolBinding(**t) for t in (agent.tool_bindings or [])
    ] if agent.tool_bindings else []

    canonical = build_canonical(
        agent_id=agent.id,
        agent_name=agent.name,
        agent_version=agent.version,
        framework=agent.framework,
        description=agent.description,
        tool_bindings=tool_bindings,
    )

    spdx_json = to_spdx(canonical)
    cyclonedx_json = to_cyclonedx(canonical)
    canonical_json = canonical.model_dump(mode="json")

    # Determine next version number
    ver_result = await db.execute(
        select(func.max(BOMRecord.version)).where(BOMRecord.agent_id == agent_id)
    )
    max_ver = ver_result.scalar() or 0

    record = BOMRecord(
        agent_id=agent_id,
        version=max_ver + 1,
        spdx_json=spdx_json,
        cyclonedx_json=cyclonedx_json,
        canonical_json=canonical_json,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return BOMGenerateResponse(
        agent_id=agent_id,
        bom_id=record.id,
        spdx=spdx_json,
        cyclonedx=cyclonedx_json,
        generated_at=record.generated_at,
    )


@router.get("/{agent_id}/bom")
async def get_latest_bom(
    agent_id: str,
    format: str = Query("spdx", pattern="^(spdx|cyclonedx)$"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BOMRecord)
        .where(BOMRecord.agent_id == agent_id)
        .order_by(BOMRecord.version.desc())
        .limit(1)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="No AIBOM found for this agent")

    if format == "spdx":
        return record.spdx_json
    return record.cyclonedx_json


@router.get("/{agent_id}/bom/versions", response_model=list[BOMVersion])
async def list_bom_versions(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(BOMRecord)
        .where(BOMRecord.agent_id == agent_id)
        .order_by(BOMRecord.version.desc())
    )
    records = result.scalars().all()
    return [
        BOMVersion(
            id=r.id,
            agent_id=r.agent_id,
            version=r.version,
            generated_at=r.generated_at,
            spdx_summary={"name": r.spdx_json.get("name", "")},
            cyclonedx_summary={
                "components": len(r.cyclonedx_json.get("components", []))
            },
        )
        for r in records
    ]
