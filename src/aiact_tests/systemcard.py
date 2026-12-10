"""system-card.yaml: declarative facts about the AI system (what no scanner can see)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_MISSING = object()


class SystemCardError(Exception):
    pass


def load_system_card(path: Path) -> dict[str, Any]:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise SystemCardError(f"{path}: cannot read system card ({exc})") from exc
    if not isinstance(data, dict):
        raise SystemCardError(f"{path}: system card must be a YAML mapping")
    return data


def lookup(card: dict[str, Any], dotted: str) -> Any:
    cur: Any = card
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def is_missing(value: Any) -> bool:
    return value is _MISSING or value is None
