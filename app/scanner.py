import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path
from typing import Any

from app.core import Finding


def normalize(tool: str, out: str) -> list[Finding]:
    items = []

    def add(
        path: str,
        line: int,
        rule: str,
        msg: str,
        cwe: int | None = None,
        level: str = "low",
    ) -> None:
        path = path.removeprefix("/src/").removeprefix("./")
        items.append(
            Finding.model_validate(
                {
                    "file": path,
                    "line_start": line,
                    "line_end": line,
                    "category": "security"
                    if cwe
                    else "logic"
                    if rule in ("F821", "F634", "F631", "F706")
                    else "style",
                    "severity": level,
                    "title": f"{tool} {rule}",
                    "rule": rule,
                    "description": msg[:750],
                    "suggestion": f"Resolve {rule} and rerun {tool}.",
                    "cwe": f"CWE-{cwe}" if cwe else None,
                    "confidence": 0.92,
                    "source": "static",
                }
            )
        )

    if tool in ("mypy", "tsc", "black", "prettier"):
        for row in out.splitlines():
            m = re.match(r"(.+?)(?:\(|:)(\d+)(?:,\d+\))?: (?:error|warning)(.*)", row)
            if m:
                add(m[1], int(m[2]), tool, m[3])
            elif row.startswith("would reformat ") or (
                tool == "prettier" and row.endswith((".js", ".ts", ".tsx", ".jsx"))
            ):
                add(row.removeprefix("would reformat "), 1, tool, "Format file")
        return items
    data = json.loads(out or "[]")
    for d in data.get("results", []) if isinstance(data, dict) else data:
        if tool == "ruff":
            add(
                d["filename"], d["location"]["row"], d["code"] or "syntax", d["message"]
            )
        elif tool == "eslint":
            for m in d["messages"]:
                add(
                    d["filePath"],
                    m.get("line", 1),
                    m.get("ruleId") or "syntax",
                    m["message"],
                )
        elif tool == "bandit":
            add(
                d["filename"],
                d["line_number"],
                d["test_id"],
                d["issue_text"],
                d["issue_cwe"]["id"],
                d["issue_severity"].lower(),
            )
        elif tool == "gitleaks":
            add(
                d["File"],
                d["StartLine"],
                d["RuleID"],
                "Potential credential. Remove and rotate.",
                798,
                "high",
            )
        elif tool == "semgrep":
            extra = d["extra"]
            match = re.search(r"CWE-(\d+)", str(extra.get("metadata")))
            if match:
                add(
                    d["path"],
                    d["start"]["line"],
                    d["check_id"],
                    extra["message"],
                    int(match[1]),
                    "medium",
                )
    return items


def scan(paths: list[str], disabled: list[str]) -> dict[str, Any]:
    commands = {
        "ruff": "ruff check --isolated --no-cache --output-format json .",
        "black": "black --check .",
        "mypy": "mypy --cache-dir=/tmp/cache .",
        "bandit": "bandit -q -r . -f json",
        "semgrep": "semgrep scan --metrics off --disable-version-check --config /opt/tools/rules.yml --json .",
        "gitleaks": "gitleaks dir . --redact --report-format json --report-path - --no-banner",
        "eslint": "eslint -c /opt/tools/eslint.config.mjs -f json .",
        "prettier": "prettier --list-different .",
    }
    patterns = json.loads(os.getenv("CUSTOM_PATTERNS", "[]"))
    if patterns:
        custom = [
            {
                "id": f"custom-{i}",
                "languages": ["python"],
                "pattern": p,
                "message": "Repository security policy",
                "metadata": {"cwe": "CWE-693"},
                "severity": "WARNING",
            }
            for i, p in enumerate(patterns)
        ]
        Path("/tmp/custom.json").write_text(json.dumps({"rules": custom}))
        commands["semgrep"] = commands["semgrep"].replace(
            "--json", "--config /tmp/custom.json --json"
        )
    js = [p for p in paths if p.endswith((".js", ".ts", ".jsx", ".tsx"))]
    results: list[dict[str, Any]] = []
    errors = []
    if not js:
        for tool in ("eslint", "prettier"):
            commands.pop(tool)
    if js:
        commands["tsc"] = (
            "tsc --noEmit --allowJs --checkJs --jsx preserve --skipLibCheck"
        )
    if not any(p.endswith(".py") for p in paths):
        for tool in ("ruff", "black", "bandit", "mypy"):
            commands.pop(tool)
    if not any(p.endswith((".py", ".go")) for p in paths):
        commands.pop("semgrep")
    for tool, cmd in commands.items():
        if tool in disabled:
            continue
        try:
            with tempfile.TemporaryFile() as f:
                proc = subprocess.run(
                    cmd.split() + (["./" + p for p in js] if tool == "tsc" else []),
                    check=False,
                    stdout=f,
                    stderr=f if tool == "black" else subprocess.DEVNULL,
                    timeout=20,
                )
                f.seek(0)
                rows = normalize(tool, f.read(2000000).decode())
                if proc.returncode and not rows:
                    errors.append(tool)
                results.extend(r.model_dump() for r in rows[:200])
        except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired):
            errors.append(tool)
    return {"results": results, "errors": errors}


def sandbox(
    files: dict[str, str], disabled: list[str], patterns: list[str] | None = None
) -> tuple[list[Finding], list[str]]:
    import docker

    client = docker.from_env()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        for name, content in files.items():
            if not re.fullmatch(r"[\w./ -]+", name) or any(
                p in ("", ".", "..") for p in name.split("/")
            ):
                raise ValueError()
            info = tarfile.TarInfo(name)
            data = content.encode()
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    c = client.containers.create(
        os.getenv("SCANNER_IMAGE", "review-scanner:local"),
        network_disabled=True,
        mem_limit="1536m",
        nano_cpus=2000000000,
        pids_limit=96,
        cap_drop=["ALL"],
        security_opt=["no-new-privileges"],
        tmpfs={"/tmp": "size=256m,noexec,mode=1777"},
        environment={
            "DISABLED": json.dumps(disabled),
            "CUSTOM_PATTERNS": json.dumps(patterns or []),
        },
    )
    try:
        c.put_archive("/src", buf.getvalue())
        c.start()
        if c.wait(timeout=220)["StatusCode"]:
            raise RuntimeError("scanner")
        result = json.loads(c.logs(stderr=False))
        return [Finding.model_validate(x) for x in result["results"]], result["errors"]
    finally:
        c.remove(force=True)


if __name__ == "__main__":
    print(
        json.dumps(
            scan(
                [str(p) for p in Path(".").rglob("*") if p.is_file()],
                json.loads(os.getenv("DISABLED", "[]")),
            )
        )
    )
