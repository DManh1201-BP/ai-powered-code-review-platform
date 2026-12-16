import hmac
import json
from unittest.mock import MagicMock, Mock

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from test_publish import Git

from app.agents import LLMClient
from app.api import app
from app.scanner import normalize
from app.store import Base
from app.worker import review


def test_command(monkeypatch):
    q = Mock()
    conn = MagicMock()
    conn.pipeline.return_value.__enter__.return_value.exists.side_effect = [
        False,
        True,
        False,
    ]
    conn.eval.side_effect = [1, 61]
    monkeypatch.setattr("app.api.Redis.from_url", lambda _: conn)
    monkeypatch.setattr("app.api.Queue", lambda **kw: q)
    monkeypatch.setenv("WEBHOOK_SECRET", "secret")
    monkeypatch.setenv("REDIS_URL", "redis://localhost")
    c = TestClient(app)

    def send(role):
        payload = json.dumps(
            {
                "action": "created",
                "repository": {"full_name": "a/b"},
                "installation": {"id": 1},
                "issue": {"pull_request": {}, "number": 2},
                "comment": {
                    "id": 123,
                    "body": "/review security",
                    "author_association": role,
                },
            }
        ).encode()
        response = c.post(
            "/webhook",
            content=payload,
            headers={
                "X-GitHub-Event": "issue_comment",
                "X-Hub-Signature-256": "sha256="
                + hmac.digest(b"secret", payload, "sha256").hex(),
            },
        )
        return 429 if response.status_code == 429 else response.json()["queued"]

    assert not send("NONE")
    assert send("OWNER")
    assert not send("OWNER")
    assert send("MEMBER") == 429
    assert q.enqueue.call_args.args[-2:] == ("/review security", "123")


def test_end_to_end(monkeypatch):
    for k in ["URL", "MODEL", "KEY"]:
        monkeypatch.setenv("LLM_" + k, "https://fake.com")
    monkeypatch.setattr("time.sleep", lambda _: None)

    def handler(req):
        prompt = json.loads(req.content)["messages"][0]["content"]
        result = (
            {"confirmed": True}
            if "Independently" in prompt
            else {
                "findings": [
                    {
                        "category": "security",
                        "severity": "high",
                        "title": "Example",
                        "description": "test",
                        "suggestion": "fix",
                        "confidence": 0.98,
                        "file": "a.py",
                        "line_start": 1,
                        "line_end": 1,
                        "cwe": "CWE-20",
                    }
                ]
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(result)}}],
                "usage": {
                    "total_tokens": 10,
                    "prompt_tokens": 5,
                    "completion_tokens": 5,
                },
            },
        )

    client = LLMClient(httpx.Client(transport=httpx.MockTransport(handler)))
    g = Git()
    g.posts = []
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        review(g, db, "a/b", 1, "/review security", "1", client, lambda *_: ([], []))
        assert client.calls == 2
        assert g.posts[0][3][0]["line"] == 1
        g.pages = lambda path: (
            [{"id": 9, "user": {"type": "Bot"}, "body": g.posts[0][2]}]
            if path.endswith("reviews")
            else [{"id": 10, "pull_request_review_id": 9, "body": "old"}]
        )
        g.request = Mock()
        review(g, db, "a/b", 1, "/review security", "2", client, lambda *_: ([], []))
        assert g.request.call_count == 2


def test_formats():
    assert (
        normalize(
            "eslint",
            '[{"filePath":"/src/x.js","messages":[{"ruleId":"test","message":"why","line":4}]}]',
        )[0].file
        == "x.js"
    )
    assert (
        normalize(
            "semgrep",
            '{"results":[{"path":"a.py","start":{"line":1},"extra":{"metadata":{"cwe":"CWE-295"},"message":"test"},"check_id":"a"}]}',
        )[0].cwe
        == "CWE-295"
    )
    assert (
        normalize("gitleaks", '[{"File":"a.py","StartLine":2,"RuleID":"key"}]')[
            0
        ].severity
        == "high"
    )
    assert normalize("black", "would reformat a.py")[0].file == "a.py"
