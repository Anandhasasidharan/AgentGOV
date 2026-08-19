from datetime import datetime
from pydantic import BaseModel, Field, field_validator

from app.schemas.bom import ToolBinding, DelegationRelationship


class AgentCreate(BaseModel):
    name: str
    version: str = "1.0.0"
    framework: str | None = None
    description: str | None = None
    tool_bindings: list[ToolBinding] = Field(default_factory=list)
    delegation_relationships: list[DelegationRelationship] = Field(default_factory=list)


class AgentUpdate(BaseModel):
    name: str | None = None
    version: str | None = None
    framework: str | None = None
    description: str | None = None
    tool_bindings: list[ToolBinding] | None = None
    delegation_relationships: list[DelegationRelationship] | None = None


class AgentResponse(BaseModel):
    id: str
    name: str
    version: str
    framework: str | None = None
    description: str | None = None
    tool_bindings: list[ToolBinding] = Field(default_factory=list)
    delegation_relationships: list[DelegationRelationship] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("tool_bindings", "delegation_relationships", mode="before")
    @classmethod
    def _null_to_list(cls, value):
        return value or []
