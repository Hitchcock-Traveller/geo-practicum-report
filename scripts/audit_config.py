"""Typed configuration and result models for practicum report audits."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_HEADINGS: Final = ("实验目的", "实验内容", "实验过程与结果", "实验总结")
DEFAULT_BANNED: Final = ("→", "->", "「", "」", "—", "——", "–")


class AuditConfig(BaseModel):
    """Frozen, user-overridable rules; no report-specific length is hardcoded."""

    model_config = ConfigDict(frozen=True)

    required_headings: tuple[str, ...] = DEFAULT_HEADINGS
    summary_heading: str = "实验总结"
    summary_paragraphs: int = Field(default=3, ge=1)
    summary_min_cjk: int | None = Field(default=None, ge=0)
    summary_max_cjk: int | None = Field(default=None, ge=0)
    banned_literals: tuple[str, ...] = DEFAULT_BANNED
    check_figure_numbers: bool = True
    check_ai_references: bool = True
    student_name: str | None = None
    require_blank_around_headings: bool = True


@dataclass(frozen=True, slots=True)
class AuditInputError(Exception):
    """An input document or configuration could not be read."""

    path: Path
    reason: str

    def __str__(self) -> str:
        """Render the failing path and its reason."""
        return f"{self.path}: {self.reason}"


@dataclass(frozen=True, slots=True)
class ConfigOverrides:
    """Optional CLI values; None means that the JSON/default value remains."""

    student_name: str | None
    minimum: int | None
    maximum: int | None


@dataclass(frozen=True, slots=True)
class Finding:
    """One machine-readable error or warning."""

    code: str
    message: str
    warning: bool = False


@dataclass(frozen=True, slots=True)
class ReportMetrics:
    """Measured values reported without imposing universal thresholds."""

    total_cjk: int
    summary_cjk: int
    summary_paragraphs: int
    figures: int


@dataclass(frozen=True, slots=True)
class AuditReport:
    """All findings and measurements produced by one audit."""

    findings: tuple[Finding, ...]
    metrics: ReportMetrics

    @property
    def passed(self) -> bool:
        """Return true when every finding is only a warning."""
        return all(finding.warning for finding in self.findings)

    @property
    def exit_code(self) -> int:
        """Map audit outcome to the public CLI contract."""
        return 0 if self.passed else 1
