import contextlib
import json
import tempfile
from pathlib import Path

from app.scanner import scan


def measure() -> dict[str, float]:
    cases = json.loads(Path("tests/benchmark/cases.json").read_text())
    expected = {
        (p, line, category, rule) for p, _, line, category, rule in cases if line
    }
    with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
        for p, source, *_ in cases:
            Path(p).write_text(source)
        report = scan([x[0] for x in cases], ["black", "semgrep", "mypy", "gitleaks"])
        if report["errors"]:
            raise RuntimeError(report["errors"])
        actual = {
            (Path(x["file"]).name, x["line_start"], x["category"], x["rule"])
            for x in report["results"]
        }
        hits = len(expected & actual)
        print("Missed", expected - actual, "Unexpected", actual - expected)
        return {
            "precision": hits / max(len(actual), 1),
            "recall": hits / len(expected),
            "false_discovery_rate": len(actual - expected) / max(len(actual), 1),
        }


if __name__ == "__main__":
    print(measure())
