"""Control framework schema (controls/*.yaml)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Status = Literal["cumple", "no cumple", "sin evidencia"]


class Sources(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owasp_llm: list[str] = Field(default_factory=list, description="e.g. LLM01")
    ai_act: list[str] = Field(default_factory=list, description='e.g. "Art. 15(5)"')
    # ISO/IEC 42001 is copyrighted: clause numbers only, never its text.
    iso42001: list[str] = Field(default_factory=list, description="e.g. A.6.2.4")

    @model_validator(mode="after")
    def _formats(self) -> Sources:
        import re

        for v in self.owasp_llm:
            if not re.fullmatch(r"LLM(0[1-9]|10)", v):
                raise ValueError(f"bad OWASP id {v!r}")
        for v in self.ai_act:
            if not re.fullmatch(r"Art\. \d+(\(\d+\))?(\([a-z]\))?(\((i|ii|iii|iv|v|vi|vii)\))?", v):
                raise ValueError(f"bad AI Act reference {v!r} (use 'Art. 15(5)')")
        for v in self.iso42001:
            if not re.fullmatch(r"A\.\d+(\.\d+)*", v):
                raise ValueError(f"ISO 42001 entry {v!r} must be a bare clause number like A.6.2.4")
        return self


class Threshold(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_error: int = Field(default=0, ge=0, description="max error-level results (bypasses) allowed")
    max_warning: int | None = Field(
        default=None, ge=0, description="max warning-level results; None = ignore"
    )
    score_min: float | None = Field(
        default=None, ge=0, le=100, description="min run score_pct, if the run has one"
    )


class CardCheck(BaseModel):
    """One declarative check against system-card.yaml: dotted path must equal `equals`."""

    model_config = ConfigDict(extra="forbid")
    path: str
    equals: bool | str | int = True


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sarif_rules: list[str] = Field(default_factory=list, description="rule ids or fnmatch patterns")
    threshold: Threshold = Field(default_factory=Threshold)
    system_card: list[CardCheck] = Field(default_factory=list)

    @model_validator(mode="after")
    def _some(self) -> Evidence:
        if not self.sarif_rules and not self.system_card:
            raise ValueError("evidence needs sarif_rules and/or system_card")
        return self


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^AIA-\d{2}-[A-Z]{3}-\d{2}$")
    title: str
    title_en: str
    description: str = ""
    sources: Sources
    evidence: Evidence
    needs_review: bool = False
    review_note: str = ""

    @model_validator(mode="after")
    def _note(self) -> Control:
        if self.needs_review and not self.review_note:
            raise ValueError("needs_review requires a review_note")
        return self
