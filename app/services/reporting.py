"""Report generation service — PDF via WeasyPrint, JSON/CSV export."""

import csv
import io
import json
from datetime import datetime, timezone

from jinja2 import Environment, PackageLoader, select_autoescape

env = Environment(
    loader=PackageLoader("app", "templates"),
    autoescape=select_autoescape(["html", "xml"]),
)


def _format_dt(dt_str: str | None) -> str:
    if not dt_str:
        return "N/A"
    return dt_str


async def generate_governance_report(
    agents_data: list[dict],
    risk_summary: dict,
    drift_events: list[dict],
    compliance_data: dict | None = None,
    output_format: str = "pdf",
) -> bytes | str:
    """Generate a governance report in PDF, JSON, or CSV format."""

    if output_format == "json":
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "report_type": "governance",
            "risk_summary": risk_summary,
            "agents": agents_data,
            "drift_events": drift_events[:50],
            "compliance": compliance_data,
        }
        return json.dumps(report, indent=2, default=str)

    if output_format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Agent Name", "Framework", "Risk Score", "Tool Count", "Has Drift", "Compliance %"])
        for agent in agents_data:
            writer.writerow([
                agent.get("name", ""),
                agent.get("framework", ""),
                agent.get("risk_score", 0),
                len(agent.get("tool_bindings", [])),
                "Yes" if agent.get("has_drift") else "No",
                agent.get("compliance_pct") or 0,
            ])
        return output.getvalue()

    # PDF
    template = env.get_template("reports/governance_report.html")
    html = template.render(
        generated_at=datetime.now(timezone.utc).isoformat(),
        risk_summary=risk_summary,
        agents=agents_data,
        drift_events=drift_events[:50],
        compliance=compliance_data,
    )

    from weasyprint import HTML
    pdf_bytes = HTML(string=html).write_pdf()
    return pdf_bytes


async def generate_compliance_report(
    compliance_data: dict,
    output_format: str = "pdf",
) -> bytes | str:
    """Generate a compliance crosswalk report."""

    if output_format == "json":
        return json.dumps(compliance_data, indent=2, default=str)

    template = env.get_template("reports/compliance_crosswalk.html")
    html = template.render(
        generated_at=datetime.now(timezone.utc).isoformat(),
        compliance=compliance_data,
    )

    from weasyprint import HTML
    pdf_bytes = HTML(string=html).write_pdf()
    return pdf_bytes
