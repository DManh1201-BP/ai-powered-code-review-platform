from app.agents import Verdict
from app.core import Finding
from app.workflow import Config, analyze, rank

f = Finding(
    file="a.py",
    line_start=1,
    line_end=1,
    category="security",
    severity="high",
    title="Risk",
    description="why",
    suggestion="fix",
    cwe="CWE-20",
    confidence=0.9,
)
lines = {"a.py": {1}}


def test_rank():
    low = f.model_copy(update={"severity": "low"})
    assert rank([low, f, f.model_copy(update={"line_end": 2})], lines, Config()) == [f]
    assert not rank([low, f], lines, Config(min_confidence=0.95))


def test_verify():
    class Fake:
        def ask(self, prompt, data, schema):
            if schema == Verdict:
                return Verdict(confirmed=False)
            return schema(findings=[])

    def scan(*_):
        return [f], []

    assert analyze({"a.py": "pass"}, lines, Config(), Fake(), scanner=scan) == ([], [])
    assert analyze({"a.py": "pass"}, lines, Config(), None, scanner=scan)[0] == []
