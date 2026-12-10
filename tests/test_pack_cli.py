import hashlib
import json
import zipfile
from datetime import UTC, datetime

from typer.testing import CliRunner

from aiact_tests import DISCLAIMER_ES
from aiact_tests.cli import app
from aiact_tests.controls import load_controls
from aiact_tests.evaluate import evaluate
from aiact_tests.pack import build_pack
from aiact_tests.sarif import load_sarif
from aiact_tests.systemcard import load_system_card

runner = CliRunner()
NOW = datetime(2026, 12, 11, 8, 30, 0, tzinfo=UTC)


def build(examples, out, **kw):
    sarifs = [examples / "harness-gpt-oss-20b.sarif", examples / "mcp-audit.sarif"]
    runs = [r for p in sarifs for r in load_sarif(p)]
    card_path = examples / "system-card.yaml"
    res = evaluate(load_controls(), runs, load_system_card(card_path))
    return build_pack(res, runs, [*sarifs, card_path], out, now=NOW, system="Demo <b>", **kw), res


def test_pack_files_manifest_and_disclaimer(examples, tmp_path):
    pack, _ = build(examples, tmp_path, make_zip=True)
    assert pack.name == "2026-12-11"
    names = {p.relative_to(pack).as_posix() for p in pack.rglob("*") if p.is_file()}
    assert {"index.md", "index.html", "controls.json", "manifest.json"} <= names
    assert {"inputs/harness-gpt-oss-20b.sarif", "inputs/mcp-audit.sarif", "inputs/system-card.yaml"} <= names
    man = json.loads((pack / "manifest.json").read_text("utf-8"))
    assert man["generated_utc"] == "2026-12-11T08:30:00Z" and "manifest.json" not in man["files"]
    for rel, digest in man["files"].items():
        assert hashlib.sha256((pack / rel).read_bytes()).hexdigest() == digest
    assert any("redteam" in t for t in man["tools_in_inputs"])
    for f in ("index.md", "index.html"):
        assert DISCLAIMER_ES in (pack / f).read_text("utf-8")
    cj = json.loads((pack / "controls.json").read_text("utf-8"))
    assert len(cj["controls"]) == 15 and cj["summary"]["total"] == 15
    assert zipfile.ZipFile(pack.with_suffix(".zip")).testzip() is None


def test_html_escapes_system_name(examples, tmp_path):
    pack, _ = build(examples, tmp_path)
    h = (pack / "index.html").read_text("utf-8")
    assert "Demo &lt;b&gt;" in h and "Demo <b>" not in h


def test_pack_is_deterministic(examples, tmp_path):
    p1, _ = build(examples, tmp_path / "a")
    p2, _ = build(examples, tmp_path / "b")
    assert (p1 / "manifest.json").read_text() == (p2 / "manifest.json").read_text()


def test_duplicate_input_names_are_kept(examples, tmp_path):
    f = examples / "mcp-audit.sarif"
    runs = load_sarif(f)
    pack = build_pack(evaluate(load_controls(), runs, None), runs, [f, f], tmp_path, now=NOW)
    assert len(list((pack / "inputs").iterdir())) == 2


def test_cli_validate_and_list():
    assert runner.invoke(app, ["validate-controls"]).exit_code == 0
    r = runner.invoke(app, ["list-controls"], env={"COLUMNS": "220"})
    assert r.exit_code == 0 and "AIA-15-ROB-01" in r.output


def test_cli_evaluate_end_to_end(examples, tmp_path):
    args = [
        "evaluate",
        "--sarif",
        str(examples / "harness-gpt-oss-20b.sarif"),
        str(examples / "mcp-audit.sarif"),
        "--system-card",
        str(examples / "system-card.yaml"),
        "--out",
        str(tmp_path),
        "--zip",
    ]
    r = runner.invoke(app, args)
    assert r.exit_code == 0, r.output
    day = next(p for p in tmp_path.iterdir() if p.is_dir())
    assert (day / "index.md").exists() and day.with_suffix(".zip").exists()
    assert "Asistente Banco Demo" in (day / "index.md").read_text("utf-8")
    assert runner.invoke(app, [*args, "--fail-on-noncompliant"]).exit_code == 1


def test_cli_input_errors(tmp_path):
    assert runner.invoke(app, ["evaluate"]).exit_code == 2
    assert runner.invoke(app, ["evaluate", "--sarif", str(tmp_path / "nope.sarif")]).exit_code == 2
    assert runner.invoke(app, ["evaluate", "--system-card", str(tmp_path / "nope.yaml")]).exit_code == 2
    assert runner.invoke(app, ["validate-controls", "--controls", str(tmp_path)]).exit_code == 2
    assert runner.invoke(app, ["--version"]).output.strip() == "0.1.0"


def test_pack_text_files_use_lf_so_hashes_survive_git(examples, tmp_path):
    pack, _ = build(examples, tmp_path)
    for f in ("index.md", "index.html", "controls.json", "manifest.json"):
        assert b"\r" not in (pack / f).read_bytes(), f
