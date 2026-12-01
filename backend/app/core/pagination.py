from typing import Annotated, Generic, TypeVar

from fastapi import Depends, Query
from pydantic import BaseModel

from app.core.config import Settings, get_settings

T = TypeVar("T")


class PageParams(BaseModel):
    page: int
    page_size: int

    @property
    def skip(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


def page_params(
    settings: Annotated[Settings, Depends(get_settings)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int | None, Query(ge=1)] = None,
) -> PageParams:
    size = page_size or settings.PAGINATION_DEFAULT_PAGE_SIZE
    return PageParams(page=page, page_size=min(size, settings.PAGINATION_MAX_PAGE_SIZE))


PageParamsDep = Annotated[PageParams, Depends(page_params)]
