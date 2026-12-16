import hmac
import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from rq import Queue

from app.api import app


def send(secret):
    payload = json.dumps(
        {
            "action": "opened",
            "number": 1,
            "repository": {"full_name": "test/synthetic"},
            "installation": {"id": 1},
        }
    ).encode()
    with TestClient(app) as c:
        return c.post(
            "/webhook",
            content=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": "sha256="
                + hmac.digest(secret.encode(), payload, "sha256").hex(),
            },
        )


def test_unavailable(monkeypatch):
    from redis.exceptions import ConnectionError as RedisDown

    def offline(*args):
        raise RedisDown()

    monkeypatch.setattr(Redis, "pipeline", offline)
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    monkeypatch.setenv("WEBHOOK_SECRET", "synthetic")
    assert send("synthetic").status_code == 503


@pytest.mark.skipif(not os.getenv("TEST_REDIS_URL"), reason="requires disposable Redis")
def test_concurrent_delivery(monkeypatch):
    url = os.environ["TEST_REDIS_URL"]
    secret = secrets.token_hex(32)
    monkeypatch.setenv("WEBHOOK_SECRET", secret)
    monkeypatch.setenv("REDIS_URL", url)
    q = Queue(connection=Redis.from_url(url))
    assert q.count == 0
    with ThreadPoolExecutor(2) as pool:
        assert sum(r.json()["queued"] for r in pool.map(send, [secret, secret])) == 1
    assert q.count == 1 and q.jobs[0].args[:3] == ("test/synthetic", 1, 1)
