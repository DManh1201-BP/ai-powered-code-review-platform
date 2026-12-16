import os
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, UniqueConstraint, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///reviews.db"), pool_pre_ping=True
)


class Base(DeclarativeBase):
    pass


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("repo", "number", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    repo: Mapped[str]
    number: Mapped[int]
    sha: Mapped[str]
    key: Mapped[str]
    started: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str]
    tokens: Mapped[int]
    cost: Mapped[float]
    calls: Mapped[int]
    errors: Mapped[int]
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSON)


def feedback(db: Session, repo: str, num: int, code: str, status: str) -> bool:
    found = False
    for r in db.scalars(
        select(Review).where(Review.repo == repo, Review.number == num)
    ):
        if any(x["id"] == code for x in r.rows):
            r.rows = [{**x, "status": status} if x["id"] == code else x for x in r.rows]
            found = True
    db.commit()
    return found
