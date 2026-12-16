import base64

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core import Finding
from app.store import Base, Review
from app.worker import review


class Git:
    base = "/repos/a/b"

    def has_check(self, sha, key):
        return False

    def get(self, path, **kw):
        if path.startswith("/pulls"):
            return {"head": {"sha": "aaa"}, "base": {"sha": "bbb"}, "state": "open"}
        return {
            "content": base64.b64encode(
                b"max_comments: 1" if "contents" in path else b"x=1"
            )
        }

    def pages(self, *args):
        return []

    def files(self, n):
        return [
            {
                "filename": "a.py",
                "status": "added",
                "sha": "a",
                "patch": "@@ -0,0 +1 @@\n+x=1",
            }
        ]

    def publish(self, *args):
        self.posts.append(args)


def test_publish():
    g = Git()
    g.posts = []
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)

    def scan(*_):
        f = Finding(
            file="a.py",
            line_start=1,
            line_end=1,
            category="style",
            severity="low",
            title="format",
            description="why",
            suggestion="fix",
            replacement="x = 1",
            confidence=1,
            source="static",
        )
        return [f, f.model_copy(update={"title": "other"})], []

    with Session(e) as db:
        for _ in range(2):
            review(g, db, "a/b", 1, "", "", None, scan)
        assert len(g.posts) == 1
        comments = g.posts[0][-1]
        assert len(comments) == 1 and "```suggestion\nx = 1" in comments[0]["body"]
        code = db.scalar(select(Review)).rows[0]["id"]
        review(g, db, "a/b", 1, "/ignore " + code, "1", None, scan)
        assert db.scalar(select(Review)).rows[0]["status"] == "dismissed"


def test_summary_checks(monkeypatch):
    from unittest.mock import Mock

    from app.workflow import Config

    g = Git()
    g.posts = []
    g.request = Mock()
    monkeypatch.setattr(
        "app.worker.config", lambda *_: Config(summary_only=True, checks=True)
    )
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    issue = Finding(
        file="a.py",
        line_start=1,
        line_end=1,
        category="style",
        severity="low",
        title="format",
        description="reason",
        suggestion="fix",
        confidence=0.9,
    )
    with Session(engine) as db:
        review(g, db, "a/b", 1, "", "", None, lambda *_: ([issue], []))
        assert not g.posts[0][-1] and "format" in g.posts[0][2]
        assert g.request.call_args.kwargs["json"]["conclusion"] == "neutral"
