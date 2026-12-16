import hmac

import httpx
from fastapi.testclient import TestClient

from app.api import app
from app.github import GitHub


def test_hook(monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", "test")
    c = TestClient(app)
    assert c.post("/webhook").status_code == 401
    assert c.post(
        "/webhook",
        content=b"{}",
        headers={
            "X-Hub-Signature-256": "sha256="
            + hmac.digest(b"test", b"{}", "sha256").hex()
        },
    ).json() == {"queued": False}


def test_git(monkeypatch):
    monkeypatch.setenv("APP_ID", "1")
    monkeypatch.setenv("PRIVATE_KEY", "fake")
    monkeypatch.setattr("jwt.encode", lambda *a, **k: "jwt")

    def handle(r):
        if "access_tokens" in r.url.path:
            return httpx.Response(201, json={"token": "ok"})
        assert r.headers["Authorization"] == "Bearer ok"
        return httpx.Response(200, json=[{"patch": "diff"}])

    g = GitHub(
        "a/b",
        1,
        httpx.Client(
            base_url="https://example.org", transport=httpx.MockTransport(handle)
        ),
    )
    assert g.files(1)[0]["patch"] == "diff"
    g.publish(1, "sha", "test", [])
