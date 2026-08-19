"""Tests for the reporting module — PDF (WeasyPrint), JSON, and CSV output.

These exercise the real generators with realistic + deliberately sparse data
and assert on the extracted PDF text, not just "no exception was raised".
"""

import pytest
from app.services.reporting import generate_governance_report, generate_compliance_report


AGENT_FULL = {
    "id": "agent-full-0001",
    "name": "CodeReviewBot",
    "version": "2.1.0",
    "framework": "CrewAI",
    "risk_score": 0.55,
    "tool_bindings": [
        {"name": "git_clone", "description": "Clones repositories", "permissions": ["read"]},
        {"name": "static_analysis", "description": "Runs SAST scanners", "permissions": ["read", "execute"]},
        {"name": "comment_pr", "description": "Posts review comments on PRs", "permissions": ["read", "write"]},
    ],
    "has_drift": True,
    "compliance_pct": 37.0,
}

AGENT_SPARSE = {
    "id": "agent-sparse-0001",
    "name": "ShellOnlyAgent",
    "version": "1.0.0",
    "framework": None,
    "risk_score": 0.0,
    "tool_bindings": [],
    "has_drift": False,
    "compliance_pct": None,
}

RISK_SUMMARY = {"high_risk": 0, "medium_risk": 1, "low_risk": 0, "total": 2}

COMPLIANCE_DATA = {
    "overall_compliance_pct": 37.0,
    "eu_ai_act": [
        {"requirement_id": "ANNEX_IV_1", "requirement_name": "Description of system and intended purpose", "status": "present", "evidence_value": "Automated code review agent"},
        {"requirement_id": "ANNEX_IV_3", "requirement_name": "Model architecture and training methodology", "status": "absent", "evidence_value": ""},
    ],
    "nist_ai_rmf": [
        {"requirement_id": "GOVERN-1", "requirement_name": "Govern: AI risk management policies", "status": "present", "evidence_value": "CrewAI"},
    ],
    "iso_42001": [
        {"requirement_id": "ISO_8_2", "requirement_name": "8.2: AI system lifecycle processes", "status": "present", "evidence_value": "2.1.0"},
    ],
}

DRIFT_EVENTS = [
    {"agent_id": "agent-full-0001", "agent_name": "CodeReviewBot", "detected_at": "2026-08-01T00:00:00Z", "changes": [{"field": "model.name"}], "acknowledged": False},
]


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    import pdfplumber
    import io
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


@pytest.mark.asyncio
async def test_governance_pdf_is_valid_and_contains_real_data():
    pdf = await generate_governance_report(
        agents_data=[AGENT_FULL, AGENT_SPARSE],
        risk_summary=RISK_SUMMARY,
        drift_events=DRIFT_EVENTS,
        compliance_data=COMPLIANCE_DATA,
        output_format="pdf",
    )
    assert pdf[:4] == b"%PDF", "Output must be a real PDF"
    text = _extract_pdf_text(pdf)

    assert "CodeReviewBot" in text
    assert "ShellOnlyAgent" in text
    assert "CrewAI" in text
    assert "0.55" in text
    assert "37.0%" in text
    assert "EU AI Act Annex IV" in text
    assert "1 / 2" in text
    assert "MEDIUM RISK" in text
    assert "Recent Drift Events" in text


@pytest.mark.asyncio
async def test_governance_pdf_handles_sparse_agent():
    """An agent with no framework, no tools, and no compliance must not break
    layout or crash generation."""
    pdf = await generate_governance_report(
        agents_data=[AGENT_SPARSE],
        risk_summary={"high_risk": 0, "medium_risk": 0, "low_risk": 0, "total": 1},
        drift_events=[],
        compliance_data=None,
        output_format="pdf",
    )
    assert pdf[:4] == b"%PDF"
    text = _extract_pdf_text(pdf)
    assert "ShellOnlyAgent" in text
    assert "No drift events detected." in text
    assert "No compliance data available." in text


@pytest.mark.asyncio
async def test_governance_json_and_csv():
    json_out = await generate_governance_report(
        agents_data=[AGENT_FULL],
        risk_summary=RISK_SUMMARY,
        drift_events=DRIFT_EVENTS,
        compliance_data=COMPLIANCE_DATA,
        output_format="json",
    )
    assert json_out.startswith("{")
    assert '"report_type": "governance"' in json_out

    csv_out = await generate_governance_report(
        agents_data=[AGENT_FULL, AGENT_SPARSE],
        risk_summary=RISK_SUMMARY,
        drift_events=[],
        output_format="csv",
    )
    lines = csv_out.strip().splitlines()
    assert lines[0].startswith("Agent Name,Framework")
    assert "CodeReviewBot,CrewAI,0.55,3,Yes,37.0" in lines[1]
    assert "ShellOnlyAgent,,0.0,0,No,0" in lines[2], "Sparse agent must render 0 compliance, not empty"


@pytest.mark.asyncio
async def test_compliance_pdf_is_valid_and_contains_real_data():
    pdf = await generate_compliance_report(
        compliance_data=COMPLIANCE_DATA,
        output_format="pdf",
    )
    assert pdf[:4] == b"%PDF"
    text = _extract_pdf_text(pdf)

    assert "Compliance Crosswalk Report" in text
    assert "37.0%" in text
    assert "ANNEX_IV_1" in text
    assert "Description of system and intended purpose" in text
    assert "Automated code review agent" in text
    assert "present" in text
    assert "absent" in text


@pytest.mark.asyncio
async def test_compliance_json():
    json_out = await generate_compliance_report(
        compliance_data=COMPLIANCE_DATA,
        output_format="json",
    )
    assert json_out.startswith("{")
    assert '"overall_compliance_pct": 37.0' in json_out