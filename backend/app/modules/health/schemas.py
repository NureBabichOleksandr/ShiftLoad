from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


class SystemStats(BaseModel):

    users_total: int
    users_blocked: int
    sites: int
    nodes_total: int
    nodes_online: int = Field(description="Nodes seen within the online window")
    nodes_offline: int
    devices: int
    measurements_24h: int
    plans_accepted: int
    audit_events_24h: int
