"""Canonical internal AIBOM model.

This is the single source of truth that can be serialized to both
SPDX 3.0 AI Profile and CycloneDX ML-BOM v1.7 formats.
"""

from datetime import datetime, timezone
from pydantic import BaseModel, Field


class ModelMetric(BaseModel):
    name: str
    value: str | float
    threshold: str | float | None = None


class EnergyConsumption(BaseModel):
    unit: str = "kWh"
    value: float
    training: float | None = None
    inference: float | None = None


class HyperParameter(BaseModel):
    name: str
    value: str | float


class DataGovernance(BaseModel):
    custodians: list[str] = Field(default_factory=list)
    retention_policy: str | None = None
    access_controls: list[str] = Field(default_factory=list)


class CompositionalData(BaseModel):
    name: str
    percentage: float
    source_url: str | None = None


class DatasetInfo(BaseModel):
    name: str
    version: str
    dataset_type: str | None = None
    download_location: str | None = None
    sensitive_data: list[str] = Field(default_factory=list)
    anonymization_method: str | None = None
    known_bias: str | None = None
    intended_use: str | None = None
    governance: DataGovernance | None = None
    classification: str | None = None
    compositional_data: list[CompositionalData] = Field(default_factory=list)


class ModelInfo(BaseModel):
    name: str
    version: str
    type_of_model: str | None = None
    download_location: str | None = None
    supplier: str | None = None
    license_concluded: str | None = None
    license_declared: str | None = None
    hyperparameters: list[HyperParameter] = Field(default_factory=list)
    metrics: list[ModelMetric] = Field(default_factory=list)
    training_info: str | None = None
    data_preprocessing: list[str] = Field(default_factory=list)
    limitations: str | None = None
    explainability: str | None = None
    energy_consumption: EnergyConsumption | None = None
    safety_risk_assessment: str | None = None
    autonomy_type: str | None = None
    use_sensitive_personal_information: str | None = None
    standard_compliance: list[str] = Field(default_factory=list)
    domain: str | None = None
    model_card: dict | None = None


class AgentMetadata(BaseModel):
    agent_id: str
    agent_name: str
    agent_version: str
    framework: str | None = None
    description: str | None = None


class ToolBinding(BaseModel):
    name: str
    description: str | None = None
    permissions: list[str] = Field(default_factory=list)


class DelegationRelationship(BaseModel):
    parent_agent_id: str
    child_agent_id: str
    relationship_type: str = "delegates_to"


class AIBOMRecord(BaseModel):
    agent: AgentMetadata
    tool_bindings: list[ToolBinding] = Field(default_factory=list)
    delegation_relationships: list[DelegationRelationship] = Field(default_factory=list)
    model: ModelInfo | None = None
    datasets: list[DatasetInfo] = Field(default_factory=list)
    discovery_source: str = "manual"
    last_discovered_at: datetime | None = None
    last_verified_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BOMGenerateResponse(BaseModel):
    agent_id: str
    bom_id: str
    spdx: dict
    cyclonedx: dict
    generated_at: datetime


class BOMVersion(BaseModel):
    id: str
    agent_id: str
    version: int
    generated_at: datetime
    spdx_summary: dict | None = None
    cyclonedx_summary: dict | None = None

    model_config = {"from_attributes": True}
