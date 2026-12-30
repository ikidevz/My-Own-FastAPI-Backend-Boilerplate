"""One shape and one set of query parameters for every list."""
from dataclasses import dataclass
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int

@dataclass
class ListParams:
    limit: Annotated[int, Query(ge=1, le=100)] = 20
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0
    q: Annotated[str | None, Query(max_length=100, description="Text search")] = None
    sort: Annotated[str | None, Query(max_length=40, description="field or -field")] = None

    def page(self, rows: list, total: int) -> dict:
        return {"items": rows, "total": total, "limit": self.limit, "offset": self.offset}
