import hmac
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from redis import Redis
from rq import Queue
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.store import Review, engine


def auth(authorization: str = Header("")) -> list[str] | None:
    for key, repos in json.loads(os.getenv("DASHBOARD_SCOPES", "{}")).items():
        if key and hmac.compare_digest(
            authorization.encode(), ("Bearer " + key).encode()
        ):
            return list(repos)
    token = os.getenv("DASHBOARD_TOKEN")
    if not token or not hmac.compare_digest(
        authorization.encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(401)

    return None


SCOPE = Depends(auth)
router = APIRouter(prefix="/api")


def home() -> FileResponse:
    return FileResponse(Path(__file__).with_name("index.html"))


@router.get("/reviews")
def history(scope: list[str] | None = SCOPE) -> list[dict[str, Any]]:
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
            for r in db.scalars(
                select(Review)
                .where(Review.repo.in_(scope) if scope is not None else Review.id > 0)
                .order_by(Review.id.desc())
                .limit(200)
            )
        ]


@router.get("/reviews/{rid}")
def detail(rid: int, scope: list[str] | None = SCOPE) -> dict[str, Any]:
    with Session(engine) as db:
        r = db.get(Review, rid)
        if not r or (scope is not None and r.repo not in scope):
            raise HTTPException(404)
        return {"summary": r.summary, "findings": r.rows}


@router.post("/reviews/{rid}/{code}/{status}")
def vote(
    rid: int,
    code: str,
    status: Literal["accepted", "resolved", "dismissed", "posted"],
    scope: list[str] | None = SCOPE,
) -> dict[str, bool]:
    with Session(engine) as db:
        r = db.get(Review, rid, with_for_update=True)
        if (
            not r
            or (scope is not None and r.repo not in scope)
            or not any(x["id"] == code for x in r.rows)
        ):
            raise HTTPException(404)
        r.rows = [{**x, "status": status} if x["id"] == code else x for x in r.rows]
        db.commit()
        return {"ok": True}


def gauges(rows: list[dict[str, Any]], depth: int) -> dict[str, float]:
    times = sorted(r["seconds"] for r in rows if r["seconds"] is not None)
    size = max(1, len(rows))
    error = sum(r["llm_error_rate"] for r in rows) / size
    cost = sum(r["cost"] for r in rows) / size
    return {
        "queue_depth": depth,
        "p95_seconds": times[(95 * len(times) - 1) // 100] if times else 0,
        "mean_error_ratio": error,
        "mean_cost_usd": cost,
        "mean_tokens": sum(r["tokens"] for r in rows) / size,
        "mean_findings": sum(sum(r["severity"].values()) for r in rows) / size,
        "alert_errors": int(error > 0.1),
        "alert_queue": int(depth > 20),
        "alert_cost": int(cost > float(os.getenv("MAX_MEAN_USD", "1"))),
    }


@router.get("/metrics")
def metrics(scope: list[str] | None = SCOPE) -> PlainTextResponse:
    if scope is not None:
        raise HTTPException(403)
    depth = Queue(connection=Redis.from_url(os.environ["REDIS_URL"])).count
    return PlainTextResponse(
        "".join(f"review_{k} {v}\n" for k, v in gauges(history(None), depth).items())
    )
