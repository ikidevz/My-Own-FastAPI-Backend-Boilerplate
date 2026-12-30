from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.listing import ListParams


def paginate(db: Session, stmt: Select, params: ListParams, *, sortable: dict, search: tuple = (),
             default: str = "id") -> tuple[list, int]:
    """Only the listed columns can be sorted or searched. "id" must be sortable."""
    if params.q and search:
        stmt = stmt.where(or_(*(c.icontains(params.q, autoescape=True) for c in search)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    wanted = params.sort or default
    column = sortable.get(wanted.removeprefix("-"))
    if column is None:
        raise AppError(422, "invalid_sort", f"Sort by one of: {', '.join(sortable)}")
    order = column.desc() if wanted.startswith("-") else column.asc()
    stmt = stmt.order_by(order, sortable["id"]).limit(params.limit).offset(params.offset)
    return list(db.scalars(stmt)), total
