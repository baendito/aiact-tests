from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from .models import Control

BUILTIN_DIR = Path(__file__).parent / "data" / "controls"


class ControlsError(Exception):
    pass


def load_controls(directory: Path | None = None) -> list[Control]:
    d = Path(directory) if directory else BUILTIN_DIR
    files = sorted([*d.glob("*.yaml"), *d.glob("*.yml")])
    if not files:
        raise ControlsError(f"{d}: no control files (*.yaml) found")
    controls: list[Control] = []
    errors: list[str] = []
    for f in files:
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{f.name}: invalid YAML ({exc})")
            continue
        if not isinstance(data, list):
            errors.append(f"{f.name}: expected a list of controls")
            continue
        for i, item in enumerate(data, 1):
            try:
                controls.append(Control.model_validate(item))
            except ValidationError as exc:
                msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
                errors.append(f"{f.name}[{i}]: {msg}")
    controls.sort(key=lambda c: c.id)
    seen: set[str] = set()
    for c in controls:
        if c.id in seen:
            errors.append(f"duplicate control id {c.id}")
        seen.add(c.id)
    if errors:
        raise ControlsError("\n".join(errors))
    return controls
