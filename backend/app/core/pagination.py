"""Pagination parameters and the paginated response envelope."""

from typing import Annotated

from fastapi import Query
from pydantic import BaseModel

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]


class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int
