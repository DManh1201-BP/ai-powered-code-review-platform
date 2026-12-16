import hashlib
import html
import re
from collections import Counter
from typing import Any

from app.core import LEVELS, Finding


def ident(f: Finding) -> str:
    return hashlib.sha256(
        f"{f.file}:{f.line_start}:{f.category}:{f.title}".encode()
    ).hexdigest()[:12]


def safe(s: str) -> str:
    return re.sub(
        r"([\[\]*_`~!|\\])",
        r"\\\1",
        html.escape(" ".join(s.split())).replace("@", "＠"),
    )[:900]


def render(
    rows: list[Finding], warnings: list[str], marker: str
) -> tuple[str, list[dict[str, Any]]]:
    counts: Counter[str] = Counter(f.severity for f in rows)
    body = [
        "## Code review",
        marker,
        "",
        "| Severity | Count |",
        "|---|---:|",
        *[f"| {s} | {counts[s]} |" for s in LEVELS],
        "",
    ]
    if warnings:
        body.append("Partial review — " + safe(", ".join(warnings)))
    comments = []
    for i, f in enumerate(rows):
        title = f"**{f.severity} · {f.category}** {safe(f.title)} {f.cwe or ''}"
        if i < 3:
            body.append(f"- {title} ({safe(f.file)} L{f.line_start})")
        msg = f"{title}\n\n{safe(f.description)}\n\n{safe(f.suggestion)}\n\nID `{ident(f)}`"
        if (
            f.replacement is not None
            and len(f.replacement) < 1500
            and "```" not in f.replacement
            and f.category != "security"
        ):
            msg += "\n```suggestion\n" + f.replacement + "\n```"
        c: dict[str, Any] = {
            "body": msg,
            "path": f.file,
            "line": f.line_end,
            "side": "RIGHT",
        }
        if f.line_start != f.line_end:
            c.update(start_line=f.line_start, start_side="RIGHT")
        comments.append(c)
    return "\n".join(body), comments
