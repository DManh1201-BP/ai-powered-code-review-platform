from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api import app
from app.store import Base, Review
from benchmark import measure


def test_dashboard(monkeypatch):
    e = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(e)
    monkeypatch.setattr("app.dashboard.engine", e)
    monkeypatch.setenv("DASHBOARD_TOKEN", "ok")
    c = TestClient(app)
    assert c.get("/").status_code == 200
    assert c.get("/api/reviews").status_code == 401
    c.headers["Authorization"] = "Bearer ok"
    with Session(e) as db:
        db.add(
            Review(
                repo="a/b",
                number=1,
                key="a",
                sha="a",
                started=datetime.now(),
                finished=datetime.now(),
                tokens=0,
                cost=0,
                calls=0,
                errors=0,
                summary="ok",
                rows=[
                    {
                        "id": "a",
                        "severity": "low",
                        "category": "style",
                        "status": "posted",
                    }
                ],
            )
        )
        db.commit()
    assert c.get("/api/reviews").json()[0]["severity"] == {"low": 1}
    assert c.post("/api/reviews/1/a/resolved").status_code == 200
    assert c.get("/api/reviews/1").json()["findings"][0]["status"] == "resolved"
    assert c.get("/api/reviews/2").status_code == 404

    monkeypatch.setenv("DASHBOARD_SCOPES", '{"restricted":["z/y"]}')
    c.headers["Authorization"] = "Bearer restricted"
    assert c.get("/api/reviews").json() == []
    assert c.get("/api/reviews/1").status_code == 404
    assert c.post("/api/reviews/1/a/dismissed").status_code == 404
    assert c.get("/api/metrics").status_code == 403


def test_benchmark():
    m = measure()
    assert m["recall"] >= 0.8 and m["false_discovery_rate"] < 0.3
