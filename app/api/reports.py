"""Report generation and dashboard API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent import Agent
from app.models.bom_record import BOMRecord
from app.models.drift_event import DriftEvent
from app.services.reporting import generate_governance_report, generate_compliance_report
from app.services.compliance import generate_crosswalk
from app.services.risk_scorer import compute_risk

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/reports/governance")
async def get_governance_report(
    format: str = Query("pdf", pattern="^(pdf|json|csv)$"),
    db: AsyncSession = Depends(get_db),
):
    """Generate a full governance report."""
    result = await db.execute(select(Agent))
    agents = result.scalars().all()

    agents_data = []
    high_risk = medium_risk = low_risk = 0
    drift_events_raw = []
    compliance_data = None
    best_compliance = (None, -1.0)  # (crosswalk dump, risk score) for the template

    for agent in agents:
        bom_result = await db.execute(
            select(BOMRecord)
            .where(BOMRecord.agent_id == agent.id)
            .order_by(BOMRecord.version.desc())
            .limit(1)
        )
        bom = bom_result.scalar_one_or_none()

        risk_score = 0.0
        compliance_pct = None
        has_drift = False

        if bom:
            risk = compute_risk(bom.canonical_json)
            risk_score = risk.overall

            if risk_score >= 0.7:
                high_risk += 1
            elif risk_score >= 0.4:
                medium_risk += 1
            else:
                low_risk += 1

            crosswalk = generate_crosswalk(agent.id, bom.id, bom.canonical_json)
            compliance_pct = crosswalk.overall_compliance_pct
            # The governance template renders one compliance table; feed it the
            # crosswalk of the highest-risk agent with a BOM (the worst case is
            # the most useful one to surface in an aggregate report).
            if risk_score > best_compliance[1]:
                best_compliance = (crosswalk, risk_score)

        drift_result = await db.execute(
            select(DriftEvent)
            .where(DriftEvent.agent_id == agent.id)
            .order_by(DriftEvent.detected_at.desc())
            .limit(5)
        )
        agent_drifts = drift_result.scalars().all()
        has_drift = len(agent_drifts) > 0
        for d in agent_drifts:
            drift_events_raw.append({
                "agent_id": agent.id,
                "agent_name": agent.name,
                "detected_at": d.detected_at.isoformat(),
                "changes": d.changes,
                "acknowledged": d.acknowledged,
            })

        agents_data.append({
            "id": agent.id,
            "name": agent.name,
            "version": agent.version,
            "framework": agent.framework,
            "risk_score": risk_score,
            "tool_bindings": agent.tool_bindings or [],
            "has_drift": has_drift,
            "compliance_pct": compliance_pct,
        })

    risk_summary = {
        "high_risk": high_risk,
        "medium_risk": medium_risk,
        "low_risk": low_risk,
        "total": len(agents),
    }

    if best_compliance[0] is not None:
        compliance_data = best_compliance[0].model_dump(mode="json")

    report_bytes = await generate_governance_report(
        agents_data=agents_data,
        risk_summary=risk_summary,
        drift_events=drift_events_raw,
        compliance_data=compliance_data,
        output_format=format,
    )

    content_type_map = {
        "pdf": "application/pdf",
        "json": "application/json",
        "csv": "text/csv",
    }

    filename = f"governance_report.{format}"
    return Response(
        content=report_bytes,
        media_type=content_type_map[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/compliance")
async def get_compliance_report(
    format: str = Query("pdf", pattern="^(pdf|json)$"),
    agent_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Generate a compliance crosswalk report for one or all agents."""
    if agent_id:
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
            raise HTTPException(status_code=404, detail="No AIBOM found")
        compliance = generate_crosswalk(agent_id, bom.id, bom.canonical_json)
    else:
        result = await db.execute(select(Agent).limit(1))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail="No agents found")
        bom_result = await db.execute(
            select(BOMRecord)
            .where(BOMRecord.agent_id == agent.id)
            .order_by(BOMRecord.version.desc())
            .limit(1)
        )
        bom = bom_result.scalar_one_or_none()
        if not bom:
            raise HTTPException(status_code=404, detail="No AIBOM found")
        compliance = generate_crosswalk(agent.id, bom.id, bom.canonical_json)

    report_data = compliance.model_dump(mode="json")
    report_bytes = await generate_compliance_report(
        compliance_data=report_data,
        output_format=format,
    )

    content_type_map = {
        "pdf": "application/pdf",
        "json": "application/json",
    }

    filename = f"compliance_crosswalk.{format}"
    return Response(
        content=report_bytes,
        media_type=content_type_map[format],
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dashboard")
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    """Dashboard summary data for the UI."""
    result = await db.execute(select(Agent))
    agents = result.scalars().all()
    total = len(agents)

    high_risk = medium_risk = low_risk = 0
    total_drift_events = 0
    open_drift_events = 0

    for agent in agents:
        bom_result = await db.execute(
            select(BOMRecord)
            .where(BOMRecord.agent_id == agent.id)
            .order_by(BOMRecord.version.desc())
            .limit(1)
        )
        bom = bom_result.scalar_one_or_none()
        if bom:
            risk = compute_risk(bom.canonical_json)
            if risk.overall >= 0.7:
                high_risk += 1
            elif risk.overall >= 0.4:
                medium_risk += 1
            else:
                low_risk += 1

        drift_result = await db.execute(
            select(DriftEvent).where(DriftEvent.agent_id == agent.id)
        )
        agent_drifts = drift_result.scalars().all()
        total_drift_events += len(agent_drifts)
        open_drift_events += sum(1 for d in agent_drifts if not d.acknowledged)

    return {
        "total_agents": total,
        "risk_breakdown": {
            "high": high_risk,
            "medium": medium_risk,
            "low": low_risk,
        },
        "drift_events": {
            "total": total_drift_events,
            "open": open_drift_events,
        },
        "reports_available": ["governance", "compliance"],
        "formats": ["pdf", "json", "csv"],
    }
