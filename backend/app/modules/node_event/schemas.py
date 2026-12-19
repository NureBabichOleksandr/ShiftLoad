import uuid
from datetime import datetime
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.node_event.enums import NodeEventKind


class NodeEventIn(BaseModel):
    occurred_at: AwareDatetime = Field(description="Event time with a time zone (UTC)")
    kind: NodeEventKind
    channel_no: int = Field(default=-1, ge=-1, le=31, description="-1 for node-wide events")
    details: dict[str, Any] | None = Field(
        default=None, description="Measured values and reasons, e.g. expected/actual current"
    )


class NodeEventBatch(BaseModel):
    """A batch of events from the node log; resending after a connection loss is safe."""

    items: list[NodeEventIn] = Field(min_length=1, max_length=1000)


class NodeEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: uuid.UUID
    node_id: uuid.UUID
    occurred_at: datetime
    kind: NodeEventKind
    channel_no: int
    details: dict[str, Any] | None
