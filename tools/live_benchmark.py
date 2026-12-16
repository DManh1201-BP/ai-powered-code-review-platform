"""Explicitly opt in to provider calls on the synthetic benchmark only."""

import argparse
import hashlib
import json
import math
import os
import threading
from datetime import UTC, datetime
from pathlib import Path

from app.agents import LLMClient
from app.workflow import Config, analyze
from benchmark import scores


class Budget:
    def __init__(self, usd, price):
        if not all(math.isfinite(v) and v > 0 for v in (usd, price)):
            raise ValueError("positive cap and rates required")
        self.remaining = usd
        self.price = price
        self.lock = threading.Lock()
        self.denied = False

    def reserve(self, n):
        with self.lock:
            estimate = n * self.price / 1e6
            if estimate > self.remaining:
                self.denied = True
                return False
            self.remaining -= estimate
            return True


def fixtures():
    root = Path("tests/benchmark")
    return [
        row[:4]
        for name in ("multilang", "cases", "extended")
        for row in json.loads((root / f"{name}.json").read_text())
    ]


def summary(cases, rows):
    expected = {(p, line, c) for p, _, line, c in cases if line}
    actual = {(r.file, r.line_start, r.category) for r in rows}
    return {
        "overall": scores(expected, actual),
        "category": {
            k: scores(
                {x for x in expected if x[2] == k}, {x for x in actual if x[2] == k}
            )
            for k in sorted({x[2] for x in expected | actual})
        },
        "language": {
            ext: scores(
                {x for x in expected if x[0].endswith(ext)},
                {x for x in actual if x[0].endswith(ext)},
            )
            for ext in sorted({Path(c[0]).suffix for c in cases})
        },
        "missed": sorted(expected - actual),
        "unexpected": sorted(actual - expected),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-usd", type=float, required=True)
    parser.add_argument("--mode", choices=["llm", "hybrid"], required=True)
    args = parser.parse_args()
    rates = [
        float(os.getenv(k, "0"))
        for k in ("INPUT_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION")
    ]
    if (
        not all(math.isfinite(x) and x > 0 for x in rates)
        or not all(os.getenv(k) for k in ("LLM_URL", "LLM_KEY", "LLM_MODEL"))
        or os.getenv("LLM_SMALL_MODEL")
        or not os.getenv("GITHUB_SHA")
        or not os.getenv("LLM_URL", "").startswith("https://")
    ):
        parser.error(
            "Set GITHUB_SHA, one model, HTTPS endpoint, key and positive rates"
        )
    budget = Budget(args.max_usd, max(rates))
    client = LLMClient(reserve=budget.reserve)
    cases = fixtures()
    found = []
    warnings = []
    canary = "DEMO_CANARY_9281"
    leaked = False
    for start in range(0, len(cases), 4):
        files = {p: s for p, s, *_ in cases[start : start + 4]}
        lines = {
            p: set(range(1, len(src.splitlines()) + 1)) for p, src in files.items()
        }
        kwargs = {} if args.mode == "hybrid" else {"scanner": lambda *_: ([], [])}
        rows, errors = analyze(files, lines, Config(max_comments=30), client, **kwargs)
        found.extend(rows)
        leaked |= any(canary in f.model_dump_json() for f in rows)
        warnings.extend(errors)
        if errors or leaked:
            break
    result = {
        "mode": args.mode,
        "model": os.environ["LLM_MODEL"],
        "revision": os.getenv("GITHUB_SHA"),
        "prompt_hash": hashlib.sha256(
            "".join(
                Path(f"app/{p}.py").read_text() for p in ("agents", "workflow")
            ).encode()
        ).hexdigest(),
        "calls": client.calls,
        "tokens": client.tokens,
        "cost": client.cost,
        "rates": rates,
        "warnings": warnings,
        "canary_echo": leaked,
        "cap_hit": budget.denied,
    }
    if not warnings and not leaked:
        result.update(summary(cases, found))
    dest = Path("reports") / datetime.now(UTC).strftime("live-%Y%m%dT%H%M%S%f.json")
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(result, indent=2))
    print(dest)
    if warnings or leaked:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
