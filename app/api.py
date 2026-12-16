import hmac
import json
import os
import re

from fastapi import FastAPI, HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError, WatchError
from rq import Queue, Retry

from app.dashboard import home, router

app = FastAPI()
app.include_router(router)
app.add_api_route("/", home, methods=["GET"])


@app.get("/healthz")
@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.post("/webhook", status_code=202)
async def hook(request: Request) -> dict[str, bool]:
    secret = os.getenv("WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(503)
    raw = bytearray()
    async for data in request.stream():
        raw.extend(data)
        if len(raw) > 2000000:
            raise HTTPException(413)
    sig = "sha256=" + hmac.digest(secret.encode(), raw, "sha256").hex()
    if not hmac.compare_digest(
        sig.encode(), request.headers.get("X-Hub-Signature-256", "").encode()
    ):
        raise HTTPException(401)
    p = json.loads(raw)
    event = request.headers.get("X-GitHub-Event")
    command = ""
    if (
        event == "issue_comment"
        and p["action"] == "created"
        and "pull_request" in p["issue"]
    ):
        command = p["comment"]["body"].strip()
        if p["comment"]["author_association"] not in (
            "OWNER",
            "MEMBER",
            "COLLABORATOR",
        ) or not re.fullmatch(r"/review(?: security)?|/ignore [a-f0-9]{12}", command):
            return {"queued": False}
        p["number"] = p["issue"]["number"]
    elif event != "pull_request" or p["action"] not in (
        "opened",
        "reopened",
        "synchronize",
        "ready_for_review",
    ):
        return {"queued": False}
    conn = Redis.from_url(os.environ["REDIS_URL"])
    key = "delivery:" + sig[7:]

    try:
        with conn.pipeline() as pipe:
            pipe.watch(key)  # type: ignore[no-untyped-call]
            if pipe.exists(key):
                return {"queued": False}
            bucket = f"rate:{p['installation']['id']}"
            count = conn.eval(
                "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],60) end;return n",
                1,
                bucket,
            )
            if int(count) > 60:
                raise HTTPException(429)
            pipe.multi()
            Queue(connection=conn).enqueue(
                "app.worker.run",
                p["repository"]["full_name"],
                p["installation"]["id"],
                p["number"],
                command,
                str(p["comment"]["id"]) if command else "",
                job_timeout=600,
                retry=Retry(max=2, interval=[15, 60]),
                pipeline=pipe,
            )
            pipe.set(key, "1", ex=86400)
            pipe.execute()
    except WatchError:
        return {"queued": False}
    except RedisError:
        raise HTTPException(503) from None
    return {"queued": True}


@app.get("/readyz")
def ready() -> dict[str, bool]:
    from app.store import engine

    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT id FROM reviews LIMIT 0")
    if not Redis.from_url(
        os.environ["REDIS_URL"], socket_connect_timeout=2, socket_timeout=2
    ).ping():
        raise HTTPException(503)
    return {"ready": True}
