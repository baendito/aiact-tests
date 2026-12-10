"""Minimal SARIF 2.1.0 reader: only what the evidence rules need."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class SarifError(Exception):
    pass


@dataclass
class Finding:
    rule_id: str
    level: str  # error | warning | note | none
    payload: str = ""
    message: str = ""


@dataclass
class SarifRun:
    source: Path
    tool: str
    tool_version: str
    label: str  # human name of the target, e.g. "gpt-oss:20b"
    rules: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    score_pct: float | None = None


def load_sarif(path: Path) -> list[SarifRun]:
    path = Path(path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SarifError(f"{path}: cannot read SARIF ({exc})") from exc
    if not isinstance(doc, dict) or doc.get("version") != "2.1.0" or not isinstance(doc.get("runs"), list):
        raise SarifError(f"{path}: not a SARIF 2.1.0 log")
    runs = []
    for i, run in enumerate(doc["runs"]):
        try:
            driver: dict[str, Any] = run["tool"]["driver"]
            props = run.get("properties") or {}
            label = props.get("model") or props.get("target") or path.stem
            runs.append(
                SarifRun(
                    source=path,
                    tool=driver["name"],
                    tool_version=str(driver.get("version", "")),
                    label=str(label) if len(doc["runs"]) == 1 else f"{label}#{i + 1}",
                    rules=[r["id"] for r in driver.get("rules", [])],
                    findings=[
                        Finding(
                            rule_id=r.get("ruleId", ""),
                            level=r.get("level", "warning"),
                            payload=(r.get("properties") or {}).get("payload", ""),
                            message=(r.get("message") or {}).get("text", ""),
                        )
                        for r in run.get("results", [])
                    ],
                    score_pct=props.get("score_pct"),
                )
            )
        except (KeyError, TypeError) as exc:
            raise SarifError(f"{path}: malformed run {i} ({exc})") from exc
    return runs
