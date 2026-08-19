"""Compliance crosswalk — maps AIBOM fields to regulatory frameworks."""

from datetime import datetime, timezone
from typing import Any

from app.schemas.compliance import ComplianceRequirement, ComplianceCrosswalkResponse


# Mapping of AIBOM fields to EU AI Act Annex IV documentation requirements
EU_AI_ACT_MAPPING: list[dict] = [
    {"id": "ANNEX_IV_1", "name": "Description of system and intended purpose", "field": "agent.description"},
    {"id": "ANNEX_IV_2", "name": "Version and development lifecycle", "field": "agent.agent_version"},
    {"id": "ANNEX_IV_3", "name": "Model architecture and training methodology", "field": "model.type_of_model"},
    {"id": "ANNEX_IV_4", "name": "Training data description and sourcing", "field": "datasets[].name"},
    {"id": "ANNEX_IV_5", "name": "Accuracy, robustness, and performance metrics", "field": "model.metrics"},
    {"id": "ANNEX_IV_6", "name": "Limitations and known biases", "field": "model.limitations"},
    {"id": "ANNEX_IV_7", "name": "Human oversight and autonomy measures", "field": "model.autonomy_type"},
    {"id": "ANNEX_IV_8", "name": "Risk assessment and mitigation", "field": "model.safety_risk_assessment"},
    {"id": "ANNEX_IV_9", "name": "Energy consumption and environmental impact", "field": "model.energy_consumption"},
    {"id": "ANNEX_IV_10", "name": "Data protection and privacy compliance", "field": "model.use_sensitive_personal_information"},
]

NIST_AI_RMF_MAPPING: list[dict] = [
    {"id": "GOVERN-1", "name": "Govern: AI risk management policies", "field": "agent.framework"},
    {"id": "GOVERN-2", "name": "Govern: Roles and responsibilities", "field": "model.supplier"},
    {"id": "MAP-1", "name": "Map: System function and purpose", "field": "agent.description"},
    {"id": "MAP-2", "name": "Map: Data sources and types", "field": "datasets[].sensitive_data"},
    {"id": "MAP-3", "name": "Map: Third-party dependencies", "field": "tool_bindings"},
    {"id": "MEASURE-1", "name": "Measure: Performance and accuracy", "field": "model.metrics"},
    {"id": "MEASURE-2", "name": "Measure: Risk assessment results", "field": "model.safety_risk_assessment"},
    {"id": "MANAGE-1", "name": "Manage: Incident response", "field": "model.limitations"},
    {"id": "MANAGE-2", "name": "Manage: Regular review and updates", "field": "discovery_source"},
]

ISO_42001_MAPPING: list[dict] = [
    {"id": "ISO_6_1", "name": "6.1: Actions to address risks and opportunities", "field": "model.safety_risk_assessment"},
    {"id": "ISO_6_2", "name": "6.2: AI objectives and planning", "field": "agent.description"},
    {"id": "ISO_7_1", "name": "7.1: Resources for AI system", "field": "tool_bindings"},
    {"id": "ISO_7_5", "name": "7.5: Documented information", "field": "discovery_source"},
    {"id": "ISO_8_1", "name": "8.1: Operational planning and control", "field": "model.type_of_model"},
    {"id": "ISO_8_2", "name": "8.2: AI system lifecycle processes", "field": "agent.agent_version"},
    {"id": "ISO_9_1", "name": "9.1: Monitoring and measurement", "field": "model.metrics"},
    {"id": "ISO_9_3", "name": "9.3: Management review", "field": "model.limitations"},
]


def _get_nested_field(data: dict, field_path: str) -> Any:
    """Get a value from a nested dict using dot notation."""
    parts = field_path.replace("[]", "").split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            results = []
            for item in current:
                if isinstance(item, dict):
                    val = item.get(part)
                    if val is not None:
                        results.append(val)
            current = results if results else None
        else:
            return None
        if current is None:
            return None
    return current


def _check_field_value(value: Any) -> tuple[str, str]:
    """Check if a field has a meaningful value."""
    if value is None:
        return "absent", ""
    if isinstance(value, str) and not value.strip():
        return "absent", ""
    if isinstance(value, list) and len(value) == 0:
        return "absent", ""
    if isinstance(value, dict) and not value:
        return "absent", ""

    if isinstance(value, str):
        return "present", value
    if isinstance(value, (list, dict)):
        return "present", str(value)
    return "present", str(value)


def generate_crosswalk(
    agent_id: str,
    bom_id: str,
    canonical: dict,
) -> ComplianceCrosswalkResponse:
    """Generate a compliance crosswalk from AIBOM fields."""
    eu_requirements = []
    for req in EU_AI_ACT_MAPPING:
        value = _get_nested_field(canonical, req["field"])
        status, evidence = _check_field_value(value)
        eu_requirements.append(ComplianceRequirement(
            framework="EU AI Act Annex IV",
            requirement_id=req["id"],
            requirement_name=req["name"],
            status=status,
            evidence_field=req["field"],
            evidence_value=evidence,
        ))

    nist_requirements = []
    for req in NIST_AI_RMF_MAPPING:
        value = _get_nested_field(canonical, req["field"])
        status, evidence = _check_field_value(value)
        nist_requirements.append(ComplianceRequirement(
            framework="NIST AI RMF",
            requirement_id=req["id"],
            requirement_name=req["name"],
            status=status,
            evidence_field=req["field"],
            evidence_value=evidence,
        ))

    iso_requirements = []
    for req in ISO_42001_MAPPING:
        value = _get_nested_field(canonical, req["field"])
        status, evidence = _check_field_value(value)
        iso_requirements.append(ComplianceRequirement(
            framework="ISO 42001",
            requirement_id=req["id"],
            requirement_name=req["name"],
            status=status,
            evidence_field=req["field"],
            evidence_value=evidence,
        ))

    all_reqs = eu_requirements + nist_requirements + iso_requirements
    present = sum(1 for r in all_reqs if r.status == "present")
    total = len(all_reqs)
    compliance_pct = round((present / max(total, 1)) * 100, 1)

    return ComplianceCrosswalkResponse(
        agent_id=agent_id,
        bom_id=bom_id,
        generated_at=datetime.now(timezone.utc),
        eu_ai_act=eu_requirements,
        nist_ai_rmf=nist_requirements,
        iso_42001=iso_requirements,
        overall_compliance_pct=compliance_pct,
    )
