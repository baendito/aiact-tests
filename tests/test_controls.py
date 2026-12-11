import pytest
import yaml
from pydantic import ValidationError

from aiact_tests.controls import BUILTIN_DIR, ControlsError, load_controls
from aiact_tests.models import Control, Sources


def ctrl(**over):
    base = {
        "id": "AIA-15-ROB-99",
        "title": "t",
        "title_en": "t",
        "sources": {"owasp_llm": ["LLM01"], "ai_act": ["Art. 15(5)"], "iso42001": ["A.6.2.4"]},
        "evidence": {"sarif_rules": ["RT-x"]},
    }
    base.update(over)
    return base


def test_builtin_has_15_valid_controls():
    cs = load_controls()
    assert len(cs) == 15
    assert [c.id for c in cs] == sorted(c.id for c in cs)
    assert all(c.sources.ai_act for c in cs)


def test_builtin_needs_review_all_have_notes_and_ids_unique():
    cs = load_controls()
    assert len({c.id for c in cs}) == 15
    assert all(c.review_note for c in cs if c.needs_review)
    # judgement-call mappings keep their rationale even once reviewed
    assert sum(bool(c.review_note) for c in cs) >= 6


def test_iso_is_clause_numbers_only():
    for c in load_controls():
        assert all(i.startswith("A.") and len(i) < 12 for i in c.sources.iso42001)


@pytest.mark.parametrize(
    "src",
    [
        {"iso42001": ["A.6.2.4 Verification and validation of the AI system"]},
        {"iso42001": ["6.2.4"]},
        {"ai_act": ["Article 15"]},
        {"owasp_llm": ["LLM11"]},
    ],
)
def test_bad_sources(src):
    with pytest.raises(ValidationError):
        Sources.model_validate(src)


@pytest.mark.parametrize(
    "over",
    [
        {"id": "bad"},
        {"evidence": {}},
        {"needs_review": True},
        {"unknown": 1},
    ],
)
def test_bad_controls(over):
    with pytest.raises(ValidationError):
        Control.model_validate(ctrl(**over))


def test_load_errors(tmp_path):
    (tmp_path / "a.yaml").write_text(yaml.safe_dump([ctrl(), ctrl()]), encoding="utf-8")
    with pytest.raises(ControlsError, match="duplicate"):
        load_controls(tmp_path)
    (tmp_path / "a.yaml").write_text("{not: a list}", encoding="utf-8")
    with pytest.raises(ControlsError, match="list"):
        load_controls(tmp_path)
    with pytest.raises(ControlsError, match="no control files"):
        load_controls(tmp_path / "empty" if (tmp_path / "empty").mkdir() is None else tmp_path)


def test_builtin_dir_exists():
    assert BUILTIN_DIR.is_dir()
