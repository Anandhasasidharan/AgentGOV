from datetime import datetime, timezone
from pydantic import BaseModel, Field


class DriftChange(BaseModel):
    field: str
    old_value: str | None = None
    new_value: str | None = None
    change_type: str = "modified"


class DriftEventResponse(BaseModel):
    id: str
    agent_id: str
    bom_id: str
    changes: list[DriftChange] = Field(default_factory=list)
    detected_at: datetime
    acknowledged: bool = False
    acknowledged_at: datetime | None = None

    model_config = {"from_attributes": True}


class DriftCheckResponse(BaseModel):
    agent_id: str
    has_drift: bool
    drift_event_id: str | None = None
    changes: list[DriftChange] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
