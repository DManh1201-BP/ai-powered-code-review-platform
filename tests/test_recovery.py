from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from test_publish import Git

from app.github import GitHub
from app.store import Base, Review
from app.worker import review
from app.workflow import Config


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.mark.parametrize("lost", ["review", "check"])
def test_recover(db, monkeypatch, lost):
    monkeypatch.setattr("app.worker.config", lambda *_: Config(checks=True))
    g = Git()
    reviews = []
    checks = []

    def publish(num, sha, body, comments):
        reviews.append({"user": {"type": "Bot"}, "body": body})
        if lost == "review":
            raise TimeoutError()

    def check(*args, **kwargs):
        checks.append(kwargs["json"]["external_id"])
        if lost == "check":
            raise TimeoutError()

    g.publish = publish
    g.pages = lambda _: reviews
    g.has_check = lambda sha, key: key in checks
    g.request = check
    scan = Mock(return_value=([], []))
    with pytest.raises(TimeoutError):
        review(g, db, "a/b", 1, "", "", None, scan)
    review(g, db, "a/b", 1, "", "", None, scan)
    assert len(reviews) == len(checks) == scan.call_count == 1
    assert db.scalar(select(Review)).finished


def test_stale_head(db):
    g = Git()
    g.posts = []
    g.get = Mock(wraps=g.get)
    original = g.get

    def update(*_):
        g.get = lambda *args, **kw: {"state": "open", "head": {"sha": "bbb"}}
        return [], []

    review(g, db, "a/b", 1, "", "", None, update)
    assert original.called and not g.posts


def test_check_pagination(monkeypatch):
    monkeypatch.setenv("APP_ID", "1")
    g = Mock()
    g.get.side_effect = [
        {"total_count": 101, "check_runs": []},
        {"total_count": 101, "check_runs": [{"external_id": "abc"}]},
    ]
    assert GitHub.has_check(g, "abc", "abc")


def test_live_budget_and_labels():
    from tools.live_benchmark import Budget, fixtures, summary

    cap = Budget(0.01, 10)
    assert cap.reserve(1000) and not cap.reserve(1)
    cases = fixtures()
    assert len(cases) == 78
    assert summary(cases, [])["overall"]["fn"] == 53
    with pytest.raises(ValueError):
        Budget(float("nan"), 1)
