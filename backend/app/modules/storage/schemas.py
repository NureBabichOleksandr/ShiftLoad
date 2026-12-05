import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

PositiveWatts = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Percent = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]


class StorageCreate(BaseModel):
    site_id: uuid.UUID
    capacity_wh: PositiveWatts
    reserve_pct: Percent = Field(description="Minimum charge that a plan does not use")
    max_power_w: PositiveWatts


class StorageUpdate(BaseModel):
    capacity_wh: PositiveWatts | None = None
    reserve_pct: Percent | None = None
    max_power_w: PositiveWatts | None = None


class StorageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    storage_id: uuid.UUID
    site_id: uuid.UUID
    capacity_wh: Decimal
    reserve_pct: Decimal
    max_power_w: Decimal
