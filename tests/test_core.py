from app.core import added
from app.scanner import normalize, scan


def test_diff():
    assert added("@@ -1,3 +3,4 @@\n x\n-old\n+new\n@@ -9 +11 @@\n+++a") == {4, 11}


def test_ruff_without_writable_cache(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "x.py").write_text("import os\n")
    (tmp_path / ".ruff_cache").touch()
    result = scan(["x.py"], ["black", "mypy", "bandit", "semgrep", "gitleaks"])
    assert result["errors"] == []
    assert [row["rule"] for row in result["results"]] == ["F401"]


def test_scan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "x.py").write_text("import os\nassert True\n")
    r = scan(["x.py"], ["semgrep", "eslint", "gitleaks", "black", "prettier", "mypy"])
    assert {x["rule"] for x in r["results"]} >= {"B101", "F401"}
    assert normalize("tsc", "x.ts(4,2): error TS123")[0].line_start == 4
