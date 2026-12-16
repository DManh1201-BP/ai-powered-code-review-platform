import re
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

LEVELS = ["critical", "high", "medium", "low", "info"]


class Finding(BaseModel):
    file: str
    line_start: int = Field(gt=0)
    line_end: int = Field(gt=0)
    category: Literal["security", "logic", "style", "refactor", "performance"]
    severity: Literal["critical", "high", "medium", "low", "info"]
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=800)
    suggestion: str = Field(max_length=1500)
    cwe: str | None = Field(default=None, pattern=r"^CWE-\d+$")
    confidence: float = Field(ge=0, le=1)
    replacement: str | None = None
    source: Literal["static", "llm"] = "llm"
    rule: str = ""

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.line_end < self.line_start or (
            self.category == "security" and not self.cwe
        ):
            raise ValueError("invalid range or CWE")
        return self


def added(patch: str) -> set[int]:
    lines = set()
    n = 0
    for row in patch.split("\n"):
        if match := re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)", row):
            n = int(match[1])
        elif n and row.startswith(("+", " ")):
            if row.startswith("+"):
                lines.add(n)
            n += 1
    return lines
