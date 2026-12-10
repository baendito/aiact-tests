"""Evidence pack: index.md/html, controls.json, copied inputs, manifest.json with SHA-256, optional zip."""

from __future__ import annotations

import hashlib
import html
import json
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from . import DISCLAIMER_EN, DISCLAIMER_ES, __version__
from .evaluate import ControlResult, summary
from .sarif import SarifRun

ICON = {"cumple": "OK", "no cumple": "FAIL", "sin evidencia": "NO EVIDENCE"}
VERIFIED = (
    "Reglamento (UE) 2024/1689, arts. 12, 13, 15 y 50: verificados contra EUR-Lex (texto original DO L, "
    "CELEX 32024R1689) el 2026-12-10 (UTC). No se leyó la versión consolidada posterior. "
    "ISO/IEC 42001:2023: solo números de cláusula del Anexo A, sin verificar contra el estándar (de pago)."
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _fmt_sources(r: ControlResult) -> str:
    s = r.control.sources
    parts = []
    if s.ai_act:
        parts.append("AI Act " + ", ".join(s.ai_act))
    if s.owasp_llm:
        parts.append("OWASP " + ", ".join(s.owasp_llm))
    if s.iso42001:
        parts.append("ISO 42001 " + ", ".join(s.iso42001))
    return " · ".join(parts)


def render_md(results: list[ControlResult], runs: list[SarifRun], generated: str, system: str) -> str:
    sm = summary(results)
    out = [
        f"# Pack de evidencia — {system}",
        "",
        f"> {DISCLAIMER_ES}  ",
        f"> {DISCLAIMER_EN}",
        "",
        f"- Generado (UTC): {generated} · aiact-tests {__version__}",
        f"- Controles: {sm['total']} → cumple {sm['cumple']} · no cumple {sm['no cumple']} · "
        f"sin evidencia {sm['sin evidencia']}",
        f"- Entradas SARIF: {', '.join(f'{r.label} ({r.tool} {r.tool_version})' for r in runs) or 'ninguna'}",
        f"- Referencias: {VERIFIED}",
        "",
        "| Control | Estado | Fuentes | Revisión |",
        "|---|---|---|---|",
    ]
    for r in results:
        rev = "needs_review" if r.control.needs_review else ""
        out.append(f"| {r.control.id} — {r.control.title} | **{r.status}** | {_fmt_sources(r)} | {rev} |")
    out += ["", "## Detalle", ""]
    for r in results:
        out.append(f"### {r.control.id} — {r.control.title} → {r.status}")
        out.append(f"*{r.control.title_en}*  ")
        if r.control.description:
            out.append(r.control.description)
        for d in r.details:
            out.append(f"- `{d.kind}` {d.subject}: {d.status} — {d.text}")
        if r.control.needs_review:
            out.append(f"- ⚠ needs_review: {r.control.review_note}")
        out.append("")
    return "\n".join(out)


def render_html(results: list[ControlResult], runs: list[SarifRun], generated: str, system: str) -> str:
    e = html.escape
    sm = summary(results)
    css = (
        "body{font:15px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}"
        "table{border-collapse:collapse;width:100%}"
        "td,th{border:1px solid #ccc;padding:.4rem .6rem;text-align:left;vertical-align:top}"
        ".cumple{background:#e6f4ea}.no-cumple{background:#fce8e6}.sin-evidencia{background:#fef7e0}"
        ".note{background:#f1f3f4;padding:.6rem 1rem;border-left:4px solid #5f6368}"
    )
    rows = []
    for r in results:
        cls = r.status.replace(" ", "-")
        det = "<br>".join(e(f"{d.kind} {d.subject}: {d.status} — {d.text}") for d in r.details)
        rev = f"<br><em>needs_review: {e(r.control.review_note)}</em>" if r.control.needs_review else ""
        rows.append(
            f"<tr class='{cls}'><td>{e(r.control.id)}</td>"
            f"<td>{e(r.control.title)}<br><small>{e(r.control.title_en)}</small></td><td><b>{e(r.status)}</b></td><td>{e(_fmt_sources(r))}</td><td>{det}{rev}</td></tr>"
        )
    return (
        "<!doctype html><html lang='es'><head><meta charset='utf-8'>"
        f"<title>Pack de evidencia — {e(system)}</title><style>{css}</style></head><body>"
        f"<h1>Pack de evidencia — {e(system)}</h1>"
        f"<p class='note'>{e(DISCLAIMER_ES)}<br>{e(DISCLAIMER_EN)}</p>"
        f"<p>Generado (UTC): {e(generated)} · aiact-tests {__version__}<br>"
        f"Controles: {sm['total']} → cumple {sm['cumple']} · no cumple {sm['no cumple']} · "
        f"sin evidencia {sm['sin evidencia']}</p>"
        f"<p><small>{e(VERIFIED)}</small></p>"
        "<table><tr><th>ID</th><th>Control</th><th>Estado</th><th>Fuentes</th><th>Evidencia</th></tr>"
        + "".join(rows)
        + "</table></body></html>\n"
    )


def build_pack(
    results: list[ControlResult],
    runs: list[SarifRun],
    inputs: list[Path],
    outdir: Path,
    *,
    system: str = "sistema sin nombre",
    now: datetime | None = None,
    make_zip: bool = False,
) -> Path:
    """Write the pack to outdir/<UTC date>/ and return that directory."""
    now = now or datetime.now(UTC)
    generated = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    pack = Path(outdir) / now.strftime("%Y-%m-%d")
    if pack.exists():
        shutil.rmtree(pack)
    (pack / "inputs").mkdir(parents=True)

    used: set[str] = set()
    for src in inputs:
        name = src.name
        i = 1
        while name in used:
            i += 1
            name = f"{i}-{src.name}"
        used.add(name)
        shutil.copyfile(src, pack / "inputs" / name)

    (pack / "index.md").write_text(
        render_md(results, runs, generated, system), encoding="utf-8", newline="\n"
    )
    (pack / "index.html").write_text(
        render_html(results, runs, generated, system), encoding="utf-8", newline="\n"
    )
    (pack / "controls.json").write_text(
        json.dumps(
            {
                "system": system,
                "generated_utc": generated,
                "disclaimer": {"es": DISCLAIMER_ES, "en": DISCLAIMER_EN},
                "summary": summary(results),
                "controls": [r.to_dict() for r in results],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    files = sorted(p for p in pack.rglob("*") if p.is_file())
    manifest = {
        "generated_utc": generated,
        "aiact_tests_version": __version__,
        "tools_in_inputs": sorted({f"{r.tool} {r.tool_version}".strip() for r in runs}),
        "files": {p.relative_to(pack).as_posix(): sha256(p) for p in files},
        "note": "manifest.json itself is not listed (a file cannot contain its own hash).",
    }
    (pack / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    if make_zip:
        zpath = pack.with_suffix(".zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(pack.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(pack.parent).as_posix())
    return pack
