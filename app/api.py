import hmac
import json
import os
import re

from fastapi import FastAPI, HTTPException, Request
from redis import Redis
from rq import Queue, Retry

from app.dashboard import home, router

app = FastAPI()
app.include_router(router)
app.add_api_route("/", home, methods=["GET"])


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
    Queue(connection=Redis.from_url(os.environ["REDIS_URL"])).enqueue(
        "app.worker.run",
        p["repository"]["full_name"],
        p["installation"]["id"],
        p["number"],
        command,
        str(p["comment"]["id"]) if command else "",
        job_timeout=600,
        retry=Retry(max=2),
    )
    return {"queued": True}
