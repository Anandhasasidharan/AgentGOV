from datetime import datetime
from pydantic import BaseModel, Field


class ComplianceRequirement(BaseModel):
    framework: str
    requirement_id: str
    requirement_name: str
    status: str = "unknown"
    evidence_field: str | None = None
    evidence_value: str | None = None
    notes: str | None = None


class ComplianceCrosswalkResponse(BaseModel):
    agent_id: str
    bom_id: str
    generated_at: datetime
    eu_ai_act: list[ComplianceRequirement] = Field(default_factory=list)
    nist_ai_rmf: list[ComplianceRequirement] = Field(default_factory=list)
    iso_42001: list[ComplianceRequirement] = Field(default_factory=list)
    overall_compliance_pct: float = 0.0
