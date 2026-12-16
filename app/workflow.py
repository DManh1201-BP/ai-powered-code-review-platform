from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agents import AGENTS, Model, Verdict
from app.context import chunks
from app.core import LEVELS, Finding
from app.scanner import sandbox


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    checks: bool = False
    summary_only: bool = False
    incremental: bool = False
    adapt_feedback: bool = False
    semgrep_patterns: list[str] = Field(default_factory=list, max_length=5)
    ignore: list[str] = []
    disabled: list[str] = []
    min_confidence: float = Field(default=0.75, ge=0, le=1)
    min_severity: Literal["critical", "high", "medium", "low", "info"] = "low"
    max_comments: int = Field(default=10, ge=1, le=30)


def rank(rows: list[Finding], lines: dict[str, set[int]], cfg: Config) -> list[Finding]:
    seen = set()
    out = []
    for f in sorted(rows, key=lambda x: (LEVELS.index(x.severity), -x.confidence)):
        if f.confidence < cfg.min_confidence or LEVELS.index(f.severity) > LEVELS.index(
            cfg.min_severity
        ):
            continue
        if (
            f.rule in cfg.disabled
            or f.line_end - f.line_start > 30
            or not all(
                i in lines.get(f.file, set())
                for i in range(f.line_start, f.line_end + 1)
            )
        ):
            continue
        key = (f.file, f.line_start, f.category, f.cwe or f.title.casefold().strip())
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


Scanner = Callable[[dict[str, str], list[str]], tuple[list[Finding], list[str]]]


def analyze(
    files: dict[str, str],
    lines: dict[str, set[int]],
    cfg: Config,
    model: Model | None,
    security: bool = False,
    scanner: Scanner = sandbox,
    tests: str = "",
) -> tuple[list[Finding], list[str]]:
    rows: list[Finding] = []
    warnings = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        if cfg.semgrep_patterns and scanner is sandbox:
            static = pool.submit(sandbox, files, cfg.disabled, cfg.semgrep_patterns)
        else:
            static = pool.submit(scanner, files, cfg.disabled)
        jobs: list[tuple[str, Future[Any]]] = []
        if model:
            for path, content in files.items():
                try:
                    parts = chunks(path, content, lines[path])
                except OverflowError:
                    warnings.append("context limit")
                    continue
                for part in parts:
                    data: dict[str, Any] = {
                        "path": path,
                        "added": sorted(lines[path]),
                        "code": part,
                        "tests": tests[:2000],
                    }
                    for name, (prompt, schema) in AGENTS.items():
                        if name in cfg.disabled or (security and name != "security"):
                            continue
                        if len(jobs) >= 30:
                            warnings.append("agent limit")
                            break
                        if path.endswith(".go"):
                            prompt += " For Go check error returns, context cancellation and goroutine lifetime."
                        if name == "logic":
                            prompt += " Include a minimal regression test in suggestion for each confirmed bug."
                        jobs.append(
                            (path, pool.submit(model.ask, prompt, data, schema))
                        )
        else:
            warnings.append("LLM disabled")
        try:
            findings, errors = static.result()
            rows.extend(findings)
            warnings.extend(errors)
        except Exception:  # noqa: BLE001
            warnings.append("scanner unavailable")
        for filename, job in jobs:
            try:
                rows.extend(
                    f.model_copy(update={"source": "llm", "rule": ""})
                    for f in job.result().findings
                    if f.file == filename
                )
            except RuntimeError:
                warnings.append("agent failed")
        ranked = rank(
            [f for f in rows if not security or f.category == "security"], lines, cfg
        )
        output: list[Finding] = []
        for f in ranked:
            if len(output) >= cfg.max_comments:
                break
            if f.severity in LEVELS[:2]:
                if not model:
                    warnings.append("verification unavailable")
                    continue
                data = {
                    "finding": f.model_dump(),
                    "context": files[f.file].split("\n")[
                        max(0, f.line_start - 16) : f.line_end + 15
                    ],
                }
                try:
                    if not model.ask(
                        "Independently verify the finding. Reject speculation and false positives.",
                        data,
                        Verdict,
                    ).confirmed:
                        continue
                except RuntimeError:
                    warnings.append("verification failed")
                    continue
            output.append(f)
    return output, sorted(set(warnings))
