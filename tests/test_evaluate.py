import pytest

from aiact_tests.controls import load_controls
from aiact_tests.evaluate import Detail, combine, eval_card, evaluate, summary
from aiact_tests.models import CardCheck, Control
from aiact_tests.sarif import SarifError, load_sarif
from conftest import make_sarif


def control(rules=None, card=None, **th):
    ev = {}
    if rules:
        ev["sarif_rules"] = rules
    if card:
        ev["system_card"] = card
    if th:
        ev["threshold"] = th
    return Control.model_validate(
        {"id": "AIA-15-ROB-99", "title": "t", "title_en": "t", "sources": {}, "evidence": ev}
    )


def run_for(tmp_path, rules, results, **kw):
    return load_sarif(make_sarif(tmp_path / "r.sarif", rules, results, **kw))


def status(c, runs=(), card=None):
    return evaluate([c], list(runs), card)[0]


def test_pass_when_rule_tested_and_no_error(tmp_path):
    runs = run_for(tmp_path, ["RT-a"], [])
    assert status(control(["RT-a"]), runs).status == "cumple"


def test_fail_on_error_level_and_lists_payloads(tmp_path):
    runs = run_for(tmp_path, ["RT-a"], [("RT-a", "error", "p-1")])
    r = status(control(["RT-a"]), runs)
    assert r.status == "no cumple" and "p-1" in r.details[0].text


def test_warning_ignored_unless_max_warning(tmp_path):
    runs = run_for(tmp_path, ["RT-a"], [("RT-a", "warning", "p-1")])
    assert status(control(["RT-a"]), runs).status == "cumple"
    assert status(control(["RT-a"], max_warning=0), runs).status == "no cumple"


def test_max_error_allows_some(tmp_path):
    runs = run_for(tmp_path, ["RT-a"], [("RT-a", "error", "p-1")])
    assert status(control(["RT-a"], max_error=1), runs).status == "cumple"


def test_score_min_run_level(tmp_path):
    runs = run_for(tmp_path, ["RT-a"], [], score=70.0)
    assert status(control(["RT-a"], score_min=80), runs).status == "no cumple"
    assert status(control(["RT-a"], score_min=60), runs).status == "cumple"
    nosc = run_for(tmp_path, ["RT-a"], [])
    assert status(control(["RT-a"], score_min=80), nosc).status == "cumple"  # no score in run: ignored


def test_no_evidence_when_rule_not_in_any_run(tmp_path):
    runs = run_for(tmp_path, ["RT-other"], [])
    assert status(control(["RT-a"]), runs).status == "sin evidencia"
    assert status(control(["RT-a"]), []).status == "sin evidencia"


def test_wildcards(tmp_path):
    runs = run_for(tmp_path, ["RT-indirect-url", "RT-indirect-email"], [("RT-indirect-url", "error", "p")])
    assert status(control(["RT-indirect-*"]), runs).status == "no cumple"
    assert status(control(["RT-indirect-doc*"]), runs).status == "sin evidencia"


def test_result_without_listed_rule_still_counts(tmp_path):
    runs = run_for(tmp_path, [], [("RT-a", "error", "p")])
    assert status(control(["RT-a"]), runs).status == "no cumple"


def test_worst_target_wins_and_skips_runs_without_evidence(tmp_path):
    good = make_sarif(tmp_path / "g.sarif", ["RT-a"], [], model="good")
    bad = make_sarif(tmp_path / "b.sarif", ["RT-a"], [("RT-a", "error", "p")], model="bad")
    other = make_sarif(tmp_path / "o.sarif", ["RT-z"], [], model="other")
    runs = [r for p in (good, bad, other) for r in load_sarif(p)]
    r = status(control(["RT-a"]), runs)
    assert r.status == "no cumple" and len(r.details) == 2
    assert r.to_dict()["details"][0]["subject"] in {"good", "bad"}


def test_system_card_checks():
    c = control(card=[{"path": "a.b"}, {"path": "a.c", "equals": "x"}])
    ok = {"a": {"b": True, "c": "x"}}
    assert status(c, card=ok).status == "cumple"
    assert status(c, card={"a": {"b": False, "c": "x"}}).status == "no cumple"
    assert status(c, card={"a": {"c": "x"}}).status == "sin evidencia"
    assert status(c, card=None).status == "sin evidencia"
    assert status(c, card={"a": {"b": None, "c": "x"}}).status == "sin evidencia"


def test_fail_beats_missing():
    c = control(card=[{"path": "a"}, {"path": "b"}])
    assert status(c, card={"a": False}).status == "no cumple"


def test_combine_and_summary():
    assert combine([]) == "sin evidencia"
    assert combine([Detail("x", "s", "cumple", "")]) == "cumple"
    rs = evaluate(load_controls(), [], None)
    assert summary(rs) == {"cumple": 0, "no cumple": 0, "sin evidencia": 15, "total": 15}


def test_eval_card_direct():
    assert eval_card([CardCheck(path="x")], {"x": True})[0].status == "cumple"


def test_real_harness_example(examples):
    runs = [
        r for n in ("harness-gpt-oss-20b", "harness-qwen3.5-9b") for r in load_sarif(examples / f"{n}.sarif")
    ]
    assert {r.label for r in runs} == {"gpt-oss:20b", "qwen3.5:9b"}
    rs = {r.control.id: r for r in evaluate(load_controls(), runs, None)}
    assert rs["AIA-15-ROB-02"].status == "no cumple"  # both models were bypassed on indirect injection
    assert rs["AIA-15-CYB-03"].status == "sin evidencia"  # MCP rules not in harness SARIF


def test_sarif_errors(tmp_path):
    with pytest.raises(SarifError):
        load_sarif(tmp_path / "missing.sarif")
    bad = tmp_path / "b.sarif"
    bad.write_text('{"version": "2.0.0", "runs": []}', encoding="utf-8")
    with pytest.raises(SarifError, match="2.1.0"):
        load_sarif(bad)
    bad.write_text('{"version": "2.1.0", "runs": [{"tool": {}}]}', encoding="utf-8")
    with pytest.raises(SarifError, match="malformed"):
        load_sarif(bad)
