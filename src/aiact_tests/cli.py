"""aiact-tests CLI. Exit codes: 0 ok, 1 non-compliant (only with --fail-on-noncompliant), 2 input error."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import DISCLAIMER_ES, __version__
from .controls import ControlsError, load_controls
from .evaluate import evaluate, summary
from .pack import build_pack
from .sarif import SarifError, SarifRun, load_sarif
from .systemcard import SystemCardError, load_system_card

app = typer.Typer(help="Compliance as code: controls -> SARIF evidence -> audit pack.", no_args_is_help=True)
console = Console()
err = Console(stderr=True)


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def _main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True, help="Show version."),
) -> None:
    pass


def _fail(msg: str) -> typer.Exit:
    err.print(f"[red]ERROR[/red] {msg}", highlight=False)
    return typer.Exit(2)


@app.command("validate-controls")
def validate_controls(
    controls_dir: Path | None = typer.Option(None, "--controls", help="Controls dir (default: built-in)."),
) -> None:
    """Validate control schemas, ids and reference formats."""
    try:
        controls = load_controls(controls_dir)
    except ControlsError as exc:
        raise _fail(str(exc)) from exc
    console.print(f"[green]OK[/green] {len(controls)} control(s) valid")


@app.command("list-controls")
def list_controls(controls_dir: Path | None = typer.Option(None, "--controls")) -> None:
    """List controls with their sources."""
    try:
        controls = load_controls(controls_dir)
    except ControlsError as exc:
        raise _fail(str(exc)) from exc
    t = Table("id", "title", "AI Act", "OWASP", "ISO 42001", "review")
    for c in controls:
        s = c.sources
        t.add_row(
            c.id,
            c.title,
            ", ".join(s.ai_act),
            ", ".join(s.owasp_llm),
            ", ".join(s.iso42001),
            "yes" if c.needs_review else "",
        )
    console.print(t)


@app.command("evaluate")
def evaluate_cmd(
    more_sarif: list[Path] = typer.Argument(None, help="More SARIF files (so `--sarif a b c` works)."),
    sarif: list[Path] = typer.Option([], "--sarif", help="SARIF files (harness, mcp-audit...). Repeatable."),
    system_card: Path | None = typer.Option(None, "--system-card", help="system-card.yaml"),
    out: Path = typer.Option(Path("evidence"), "--out", help="Output directory; pack goes in <out>/<date>/."),
    controls_dir: Path | None = typer.Option(None, "--controls"),
    system: str = typer.Option("sistema sin nombre", "--system", help="System name shown in the pack."),
    zip_: bool = typer.Option(False, "--zip", help="Also write <date>.zip."),
    fail_on_noncompliant: bool = typer.Option(False, "--fail-on-noncompliant"),
) -> None:
    """Evaluate every control and write the evidence pack."""
    sarif = [*sarif, *(more_sarif or [])]
    if not sarif and system_card is None:
        raise _fail("give at least one --sarif and/or --system-card")
    try:
        controls = load_controls(controls_dir)
        runs: list[SarifRun] = [r for p in sarif for r in load_sarif(p)]
        card = load_system_card(system_card) if system_card else None
    except (ControlsError, SarifError, SystemCardError) as exc:
        raise _fail(str(exc)) from exc
    results = evaluate(controls, runs, card)
    if card and system == "sistema sin nombre":
        system = str((card.get("system") or {}).get("name", system))
    inputs = [*sarif, *([system_card] if system_card else [])]
    pack = build_pack(results, runs, inputs, out, system=system, now=datetime.now(UTC), make_zip=zip_)

    t = Table("control", "estado")
    style = {"cumple": "green", "no cumple": "red", "sin evidencia": "yellow"}
    for r in results:
        t.add_row(f"{r.control.id} {r.control.title}", f"[{style[r.status]}]{r.status}[/]")
    console.print(t)
    sm = summary(results)
    console.print(
        f"{sm['cumple']} cumple · {sm['no cumple']} no cumple · {sm['sin evidencia']} sin evidencia -> {pack}"
    )
    console.print(f"[dim]{DISCLAIMER_ES}[/dim]")
    if fail_on_noncompliant and sm["no cumple"]:
        raise typer.Exit(1)
