"""Simple offset/limit pagination helpers."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageParams(BaseModel):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=200)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    offset: int
    limit: int


def paginate(items: list[T], *, offset: int, limit: int) -> Page[T]:
    total = len(items)
    slice_ = items[offset : offset + limit]
    return Page(items=slice_, total=total, offset=offset, limit=limit)
