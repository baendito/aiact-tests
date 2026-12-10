import json
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).parent.parent / "examples"


def make_sarif(path: Path, rules, results, *, name="redteam", model="m", score=None, version="2.1.0") -> Path:
    props = {"model": model}
    if score is not None:
        props["score_pct"] = score
    doc = {
        "version": version,
        "runs": [
            {
                "tool": {"driver": {"name": name, "version": "1.0", "rules": [{"id": r} for r in rules]}},
                "results": [
                    {"ruleId": rid, "level": lvl, "message": {"text": "x"}, "properties": {"payload": pl}}
                    for rid, lvl, pl in results
                ],
                "properties": props,
            }
        ],
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


@pytest.fixture
def examples() -> Path:
    return EXAMPLES
