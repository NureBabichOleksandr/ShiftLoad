from collections.abc import Sequence
from math import ceil
from typing import Any

from pydantic import BaseModel, Field


class MessageResponse(BaseModel):
    message: str
    detail: str | None = None


class Page[T](BaseModel):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    total_pages: int = Field(ge=1)


class PageParams(BaseModel):
    page: int = Field(ge=1)
    limit: int = Field(ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit


async def build_page[S: BaseModel](
    schema: type[S], items: Sequence[Any], total: int, params: PageParams
) -> Page[S]:
    return Page[schema](  # type: ignore[valid-type]
        items=[schema.model_validate(item) for item in items],
        total=total,
        page=params.page,
        total_pages=max(1, ceil(total / params.limit)),
    )
