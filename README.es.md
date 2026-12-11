# aiact-tests

**Cumplimiento como código para sistemas con LLM.** Traduce 15 controles (Reglamento (UE) 2024/1689 arts. 12, 13, 15 y 50, OWASP LLM Top 10 2025 y números de cláusula de ISO/IEC 42001) en evidencia ejecutable: lee el SARIF de `llm-redteam-harness` y de `mcp-audit`, más un `system-card.yaml` con lo que ningún escáner ve, y genera un **pack de evidencia** (índice en Markdown y HTML, `controls.json`, copia de las entradas y `manifest.json` con SHA-256).

> **Herramienta de apoyo técnico. No es asesoramiento jurídico ni certificación de conformidad.** Indica qué evidencia técnica hay y cuál falta; no dice si cumples la ley ni si tu sistema es de «alto riesgo».

## Uso

```
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\aiact-tests evaluate --sarif examples\harness-gpt-oss-20b.sarif examples\mcp-audit.sarif --system-card examples\system-card.yaml --out evidence --zip
```
Cada control sale como `cumple`, `no cumple` o `sin evidencia`. Con varios SARIF (uno por modelo o servidor), un control solo cumple si cumplen **todos** los que tienen evidencia. En el ejemplo de `examples/evidence/` el SARIF del harness es real; el de MCP es un escaneo real de mcp-audit sobre el laboratorio vulnerable DVLA y el `system-card.yaml` es ilustrativo.

Los artículos del Reglamento se comprobaron contra EUR-Lex (texto original) el 2026-12-10; la versión consolidada posterior no se leyó. De ISO/IEC 42001 solo se incluyen números de cláusula, sin verificar contra el estándar. Cada mapeo discutible lleva una `review_note` con su justificación (6 de 15 revisados el 2026-12-11); que los confirme alguien con perfil jurídico o de GRC antes de apoyarse en ellos.

Detalles, limitaciones y lista de controles: [README.md](README.md).
