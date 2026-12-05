from typing import Annotated

from fastapi import Depends, Query

from app.core.schemas import PageParams


async def get_page_params(
    page: Annotated[int, Query(ge=1, description="Page number, starting from 1")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Page size")] = 20,
) -> PageParams:
    return PageParams(page=page, limit=limit)


PageDep = Annotated[PageParams, Depends(get_page_params)]
