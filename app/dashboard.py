import hmac
import os
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.store import Review, engine


def auth(authorization: str = Header("")) -> None:
    token = os.getenv("DASHBOARD_TOKEN")
    if not token or not hmac.compare_digest(
        authorization.encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(401)


router = APIRouter(prefix="/api", dependencies=[Depends(auth)])


def home() -> FileResponse:
    return FileResponse(Path(__file__).with_name("index.html"))


@router.get("/reviews")
def history() -> list[dict[str, Any]]:
    with Session(engine) as db:
        return [
            {
                "id": r.id,
                "repo": r.repo,
                "number": r.number,
                "sha": r.sha,
                "date": r.started.date(),
                "seconds": (r.finished - r.started).total_seconds()
                if r.finished
                else None,
                "tokens": r.tokens,
                "cost": r.cost,
                "llm_error_rate": r.errors / max(1, r.calls),
                **{
                    k: Counter(x[k] for x in r.rows)
                    for k in ("category", "severity", "status")
                },
            }
            for r in db.scalars(select(Review).order_by(Review.id.desc()).limit(200))
        ]


@router.get("/reviews/{rid}")
def detail(rid: int) -> dict[str, Any]:
    with Session(engine) as db:
        r = db.get(Review, rid)
        if not r:
            raise HTTPException(404)
        return {"summary": r.summary, "findings": r.rows}


@router.post("/reviews/{rid}/{code}/{status}")
def vote(
    rid: int, code: str, status: Literal["accepted", "resolved", "dismissed", "posted"]
) -> dict[str, bool]:
    with Session(engine) as db:
        r = db.get(Review, rid, with_for_update=True)
        if not r or not any(x["id"] == code for x in r.rows):
            raise HTTPException(404)
        r.rows = [{**x, "status": status} if x["id"] == code else x for x in r.rows]
        db.commit()
        return {"ok": True}
