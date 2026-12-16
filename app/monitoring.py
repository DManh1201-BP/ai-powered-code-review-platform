import json
import os
import re
import uuid

import httpx


def report_failure(pr: int) -> None:
    """Send only an allowlisted envelope, never exception data or request bodies."""
    dsn = os.getenv("SENTRY_DSN", "")
    m = re.fullmatch(r"https://([a-zA-Z0-9]+)@([a-zA-Z0-9.-]+)/(\d+)", dsn)
    if not m:
        return
    event_id = uuid.uuid4().hex
    envelope = "\n".join(
        json.dumps(item)
        for item in [
            {"event_id": event_id, "dsn": dsn},
            {"type": "event"},
            {
                "event_id": event_id,
                "platform": "python",
                "level": "error",
                "message": "Review worker failed",
                "tags": {"pr": str(pr)},
            },
        ]
    )
    try:
        httpx.post(
            f"https://{m[2]}/api/{m[3]}/envelope/",
            content=envelope + "\n",
            headers={"Content-Type": "application/x-sentry-envelope"},
            timeout=3,
        )
    except httpx.HTTPError:
        return
