import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.node.enums import NodeStatus


class NodeCreate(BaseModel):
    serial_number: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    current_limit_ma: int = Field(gt=0, le=1_000_000, description="Total current limit, mA")
    firmware_version: str | None = Field(default=None, max_length=32)
    site_id: uuid.UUID | None = Field(default=None, description="Bind to a site immediately")


class NodeUpdate(BaseModel):
    """site_id: uuid binds/rebinds, null unbinds, absent leaves it unchanged."""

    site_id: uuid.UUID | None = None
    current_limit_ma: int | None = Field(default=None, gt=0, le=1_000_000)
    firmware_version: str | None = Field(default=None, max_length=32)
    status: NodeStatus | None = None


class NodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    node_id: uuid.UUID
    site_id: uuid.UUID | None
    serial_number: str
    firmware_version: str | None
    status: NodeStatus
    last_seen_at: datetime | None
    current_limit_ma: int


class NodeCredentials(BaseModel):
    """Response of registration / key rotation. api_key is shown only once."""

    node: NodeRead
    api_key: str = Field(description="Sent by the node in the X-Device-Key header")
