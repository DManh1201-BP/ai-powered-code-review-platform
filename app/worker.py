import base64
import logging
import os
import re
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import httpx
import yaml
from redis import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents import LLMClient, Model
from app.context import LANG
from app.core import Finding, added
from app.github import GitHub
from app.publisher import ident, render
from app.scanner import sandbox
from app.store import Review, engine, feedback
from app.workflow import Config, Scanner, analyze


def decode(d: dict[str, Any]) -> str:
    if d.get("size", 0) > 160000:
        raise ValueError()
    return base64.b64decode(d["content"]).decode()


def config(g: GitHub, sha: str) -> Config:
    try:
        raw = decode(g.get("/contents/.codereview.yml", params={"ref": sha}))
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return Config()
        raise
    if len(raw) > 8192 or "&" in raw:
        raise ValueError("configuration")
    return Config.model_validate(yaml.safe_load(raw) or {})


def collect(
    g: GitHub, num: int, cfg: Config
) -> tuple[dict[str, str], dict[str, set[int]], list[str]]:
    files: dict[str, str] = {}
    lines = {}
    warnings = []
    total = 0
    for item in g.files(num):
        p = item["filename"]
        if (
            Path(p).suffix not in LANG
            or item["status"] == "removed"
            or not re.fullmatch(r"[\w./ -]+", p)
            or any(s in (".", "..", "") for s in p.split("/"))
        ):
            continue
        if any(
            fnmatchcase(p, x)
            for x in [
                "*.min.js",
                "*.generated.*",
                "*.lock.*",
                "*vendor/*",
                "*dist/*",
                "*node_modules/*",
                "*generated/*",
                *cfg.ignore,
            ]
        ):
            continue
        patch = item.get("patch", "")
        total += len(patch.encode())
        if total > 100000 or len(files) >= 20:
            warnings.append("diff limit")
            break
        if not patch:
            warnings.append("missing patch")
            continue
        changes = added(patch)
        if not changes:
            continue
        try:
            code = decode(g.get("/git/blobs/" + item["sha"]))
        except ValueError:
            warnings.append("large or binary file")
            continue
        if "\0" in code or "@generated" in code[:500]:
            continue
        files[p] = code
        lines[p] = changes
    return files, lines, warnings


def related_tests(g: GitHub, sha: str, files: dict[str, str]) -> str:
    changed = "\n".join(c for p, c in files.items() if "test" in p)
    if changed or not files:
        return changed[:2000]
    for p in list(files)[:3]:
        path = Path(p)
        if not re.fullmatch(r"[\w.-]+", path.stem):
            continue
        target = (
            f"tests/test_{path.stem}.py"
            if path.suffix == ".py"
            else path.with_name(path.stem + ".test" + path.suffix).as_posix()
        )
        try:
            return decode(g.get("/contents/" + target, params={"ref": sha}))[:2000]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            continue
    return ""


def review(
    g: GitHub,
    db: Session,
    repo: str,
    num: int,
    command: str,
    delivery: str,
    model: Model | None,
    scanner: Scanner = sandbox,
) -> None:
    if command.startswith("/ignore "):
        feedback(db, repo, num, command.split()[1], "dismissed")
        return
    path = f"/pulls/{num}"
    pr = g.get(path)
    if pr["state"] != "open":
        return
    sha = pr["head"]["sha"]
    key = sha + ("-" + delivery if command else "")
    marker = f"<!-- review-platform:{key} -->"
    query = select(Review).where(Review.repo == repo, Review.number == num)
    history = list(db.scalars(query))
    current = next((r for r in history if r.key == key), None)
    if current and current.finished:
        return
    if not current:
        cfg = config(g, pr["base"]["sha"])
        start = datetime.now(UTC)
        files, lines, warnings = collect(g, num, cfg)
        if pr.get("changed_files", 0) > 100:
            warnings.append("file limit")
        tests = related_tests(g, sha, files) if model else ""
        rows, errors = (
            analyze(
                files, lines, cfg, model, command == "/review security", scanner, tests
            )
            if files
            else ([], [])
        )
        ignored = {
            x["id"] for r in history for x in r.rows if x["status"] == "dismissed"
        }
        rows = [f for f in rows if ident(f) not in ignored]
        body, _ = render(rows, warnings + errors, marker)
        current = Review(
            repo=repo,
            number=num,
            sha=sha,
            key=key,
            started=start,
            summary=body,
            rows=[dict(**f.model_dump(), id=ident(f), status="pending") for f in rows],
            tokens=getattr(model, "tokens", 0),
            cost=getattr(model, "cost", 0.0),
            calls=getattr(model, "calls", 0),
            errors=getattr(model, "errors", 0),
        )
        db.add(current)
        db.commit()
    if g.get(path)["head"]["sha"] != sha:
        return
    previous = g.pages(path + "/reviews")
    if not any(
        marker in (x["body"] or "") and x["user"]["type"] == "Bot" for x in previous
    ):
        _, comments = render(
            [Finding.model_validate(x) for x in current.rows], [], marker
        )
        g.publish(num, sha, current.summary, comments)
    current.finished = datetime.now(UTC)
    current.rows = [{**x, "status": "posted"} for x in current.rows]
    db.commit()
    old = {
        f"<!-- review-platform:{r.key} -->"
        for r in history
        if r.key != key and r.finished
    }
    superseded = set()
    for x in previous:
        if (
            x["user"]["type"] == "Bot"
            and any(m in (x["body"] or "") for m in old)
            and "Superseded" not in x["body"]
        ):
            superseded.add(x["id"])
            g.request(
                "PUT",
                g.base + path + f"/reviews/{x['id']}",
                json={"body": "Superseded by " + sha[:8] + "\n\n" + x["body"]},
            )

    if superseded:
        for comment in g.pages(path + "/comments"):
            if (
                comment["pull_request_review_id"] in superseded
                and "Superseded by" not in comment["body"]
                and not comment.get("in_reply_to_id")
            ):
                g.request(
                    "PATCH",
                    g.base + f"/pulls/comments/{comment['id']}",
                    json={
                        "body": "Superseded by " + sha[:8] + "\n\n" + comment["body"]
                    },
                )


def run(
    repo: str, installation: int, num: int, command: str = "", delivery: str = ""
) -> None:
    redis = Redis.from_url(os.environ["REDIS_URL"])
    try:
        with (
            redis.lock(f"review:{repo}:{num}", timeout=610, blocking_timeout=120),
            Session(engine) as db,
        ):
            g = GitHub(repo, installation)
            model = LLMClient() if os.getenv("LLM_KEY") else None
            review(g, db, repo, num, command, delivery, model)
        logging.getLogger(__name__).info('{"event":"review_complete","pr":%d}', num)
    except Exception:  # noqa: BLE001
        raise RuntimeError("review failed") from None
