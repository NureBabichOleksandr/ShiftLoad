import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.modules.site.enums import MemberRole, Strategy


def _validate_timezone(value: str) -> str:  # sync: Pydantic validator
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Unknown IANA time zone") from exc
    return value


TimeZoneName = Annotated[str, Field(max_length=64), AfterValidator(_validate_timezone)]
PeakPower = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class SiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    timezone: TimeZoneName = "Europe/Kyiv"
    strategy: Strategy
    pv_peak_power_w: PeakPower
    auto_accept_plans: bool = False


class SiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    timezone: TimeZoneName | None = None
    strategy: Strategy | None = None
    pv_peak_power_w: PeakPower | None = None
    auto_accept_plans: bool | None = None


class SiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    site_id: uuid.UUID
    name: str
    timezone: str
    strategy: Strategy
    pv_peak_power_w: Decimal
    auto_accept_plans: bool
    created_at: datetime


class MemberCreate(BaseModel):
    email: EmailStr = Field(description="E-mail of a registered user")
    role: MemberRole


class MemberUpdate(BaseModel):
    role: MemberRole


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    site_id: uuid.UUID
    role: MemberRole
    granted_at: datetime
