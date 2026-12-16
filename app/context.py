from pathlib import Path

import tree_sitter_go as go
import tree_sitter_javascript as js
import tree_sitter_python as py
import tree_sitter_typescript as ts
from tree_sitter import Language, Parser

LANG = {
    ".go": go.language,
    ".py": py.language,
    ".js": js.language,
    ".jsx": js.language,
    ".ts": ts.language_typescript,
    ".tsx": ts.language_tsx,
}


def chunks(path: str, code: str, lines: set[int], limit: int = 14000) -> list[str]:
    root = Parser(Language(LANG[Path(path).suffix]())).parse(code.encode()).root_node
    rows = code.split("\n")

    def block(a: int, b: int) -> str:
        return "\n".join(f"{i}: {rows[i - 1]}" for i in range(a, b + 1))

    full = block(1, len(rows))
    if len(full) <= limit:
        return [full]
    imports = []
    parts = []
    for node in root.named_children:
        a, b = node.start_point.row + 1, node.end_point.row + 1
        if "import" in node.type:
            imports.append(block(a, b))
        elif any(a <= i <= b for i in lines):
            parts.append(block(a, b))
    prefix = "\n".join(imports)[: limit // 5]
    result = []
    current = prefix
    for part in parts:
        if len(prefix) + len(part) + 1 > limit:
            raise OverflowError("AST block exceeds budget")
        if len(current) + len(part) + 1 > limit:
            result.append(current)
            current = prefix
        current += "\n" + part
    if current:
        result.append(current)
    return result
