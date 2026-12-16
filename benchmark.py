import contextlib
import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from app.scanner import scan


def scores(expected, actual):
    tp = len(expected & actual)
    return {
        "tp": tp,
        "fp": len(actual) - tp,
        "fn": len(expected) - tp,
        "precision": tp / max(len(actual), 1),
        "recall": tp / max(len(expected), 1),
        "f1": 2 * tp / max(len(actual) + len(expected), 1),
        "false_discovery_rate": len(actual - expected) / max(1, len(actual)),
    }


def measure():
    root = Path("tests/benchmark")
    cases = json.loads((root / "cases.json").read_text()) + json.loads(
        (root / "extended.json").read_text()
    )
    expected = {
        (p, line, c, r, s[0] if s else "high" if r == "B501" else "low")
        for p, _, line, c, r, *s in cases
        if line
    }
    clean = {x[0] for x in cases if not x[2]}
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        for p, src, *_ in cases:
            Path(p).write_text(src)
        report = scan([x[0] for x in cases], ["black", "semgrep", "mypy", "gitleaks"])
        if report["errors"]:
            raise RuntimeError(report["errors"])
        actual = {
            (
                Path(x["file"]).name,
                x["line_start"],
                x["category"],
                x["rule"],
                x["severity"],
            )
            for x in report["results"]
        }
    metrics = scores(expected, actual)
    for index, name in [(2, "category"), (4, "severity")]:
        metrics[name] = {
            key: scores(
                {x for x in expected if x[index] == key},
                {x for x in actual if x[index] == key},
            )
            for key in sorted({x[index] for x in expected | actual})
        }
    return {
        **metrics,
        "clean_fpr": len(clean & {x[0] for x in actual}) / len(clean),
        "clean": len(clean),
        "missed": sorted(expected - actual),
        "unexpected": sorted(actual - expected),
        "agent_version": hashlib.sha256(
            Path("app/agents.py").read_text().encode()
        ).hexdigest()[:12],
        "model": "static",
        "revision": os.getenv("GITHUB_SHA"),
    }


if __name__ == "__main__":
    m = measure()
    dest = Path("reports") / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f.json")
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(m, indent=2))
    print(dest, {k: v for k, v in m.items() if isinstance(v, (float, int))})
    if (
        min(m["precision"], m["recall"]) < 0.8
        or max(m["clean_fpr"], m["false_discovery_rate"]) >= 0.3
    ):
        raise SystemExit(1)
