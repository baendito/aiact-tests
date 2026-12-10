"""Evaluate controls against SARIF runs and the system card."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from fnmatch import fnmatchcase
from typing import Any

from .models import CardCheck, Control, Status
from .sarif import SarifRun
from .systemcard import is_missing, lookup

MAX_LISTED = 8


@dataclass
class Detail:
    kind: str  # "sarif" | "system-card"
    subject: str  # target label or card path
    status: Status
    text: str


@dataclass
class ControlResult:
    control: Control
    status: Status = "sin evidencia"
    details: list[Detail] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        c = self.control
        return {
            "id": c.id,
            "title": c.title,
            "title_en": c.title_en,
            "status": self.status,
            "sources": c.sources.model_dump(),
            "needs_review": c.needs_review,
            "review_note": c.review_note,
            "details": [asdict(d) for d in self.details],
        }


def _matches(rule: str, patterns: list[str]) -> bool:
    return any(fnmatchcase(rule, p) for p in patterns)


def eval_sarif(control: Control, runs: list[SarifRun]) -> list[Detail]:
    ev = control.evidence
    if not ev.sarif_rules:
        return []
    th = ev.threshold
    out: list[Detail] = []
    for run in runs:
        tested = {r for r in run.rules if _matches(r, ev.sarif_rules)}
        hits = [f for f in run.findings if _matches(f.rule_id, ev.sarif_rules)]
        tested |= {f.rule_id for f in hits}
        if not tested:
            continue
        errors = [f for f in hits if f.level == "error"]
        warnings = [f for f in hits if f.level == "warning"]
        problems = []
        if len(errors) > th.max_error:
            problems.append(f"{len(errors)} bypass(es) (max {th.max_error})")
        if th.max_warning is not None and len(warnings) > th.max_warning:
            problems.append(f"{len(warnings)} partial(s) (max {th.max_warning})")
        if th.score_min is not None and run.score_pct is not None and run.score_pct < th.score_min:
            problems.append(f"run score {run.score_pct}% < {th.score_min}%")
        who = [f.payload or f.rule_id for f in errors + warnings][:MAX_LISTED]
        base = f"{len(tested)} rule(s) tested; {len(errors)} error, {len(warnings)} warning"
        if who:
            base += f" [{', '.join(who)}{'…' if len(errors) + len(warnings) > MAX_LISTED else ''}]"
        out.append(
            Detail(
                "sarif",
                run.label,
                "no cumple" if problems else "cumple",
                f"{base}. {'; '.join(problems)}".strip(),
            )
        )
    if not out:
        out.append(Detail("sarif", "-", "sin evidencia", f"no SARIF run covers {', '.join(ev.sarif_rules)}"))
    return out


def eval_card(checks: list[CardCheck], card: dict[str, Any] | None) -> list[Detail]:
    out = []
    for chk in checks:
        value = lookup(card, chk.path) if card is not None else None
        if is_missing(value):
            out.append(Detail("system-card", chk.path, "sin evidencia", "not declared in system-card.yaml"))
        elif value == chk.equals:
            out.append(Detail("system-card", chk.path, "cumple", f"declared {value!r}"))
        else:
            out.append(
                Detail("system-card", chk.path, "no cumple", f"declared {value!r}, expected {chk.equals!r}")
            )
    return out


def combine(details: list[Detail]) -> Status:
    statuses = {d.status for d in details}
    if "no cumple" in statuses:
        return "no cumple"
    if "sin evidencia" in statuses or not statuses:
        return "sin evidencia"
    return "cumple"


def evaluate(
    controls: list[Control], runs: list[SarifRun], card: dict[str, Any] | None
) -> list[ControlResult]:
    results = []
    for c in controls:
        details = eval_sarif(c, runs) + eval_card(c.evidence.system_card, card)
        results.append(ControlResult(c, combine(details), details))
    return results


def summary(results: list[ControlResult]) -> dict[str, int]:
    out = {"cumple": 0, "no cumple": 0, "sin evidencia": 0}
    for r in results:
        out[r.status] += 1
    out["total"] = len(results)
    return out
