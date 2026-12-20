"""Pagination commune : ?page=1&size=20 → {items, total, page, size, pages}."""
from math import ceil
from typing import Any, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel

T = TypeVar("T")


class PageParams:
    def __init__(self, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
        self.page = page
        self.size = size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


def paginate(items: list[Any], total: int, params: PageParams) -> dict:
    return {
        "items": items, "total": total, "page": params.page, "size": params.size,
        "pages": max(1, ceil(total / params.size)) if total else 1,
    }


def where(clauses: list[str]) -> str:
    return (" WHERE " + " AND ".join(clauses)) if clauses else ""
