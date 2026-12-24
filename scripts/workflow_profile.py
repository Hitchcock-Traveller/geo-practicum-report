"""Profile validation and effective audit configuration builder."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, TypeVar, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from audit_config import AuditConfig
from workflow_docx import measure_template
from workflow_spec import fail, norm_heading

if TYPE_CHECKING:
    from pathlib import Path

_T = TypeVar("_T")


class ProfileInput(BaseModel):
    """Per-report configurable profile; never hardcodes one report's numbers."""

    model_config = ConfigDict(extra="forbid")

    domain: str = ""
    software: list[str] = Field(default_factory=list)
    data_types: list[str] = Field(default_factory=list)
    template_path: str | None = None
    required_headings: list[str] | None = None
    summary_heading: str | None = None
    summary_paragraphs: int | None = Field(default=None, ge=1)
    summary_min_cjk: int | None = Field(default=None, ge=0)
    summary_max_cjk: int | None = Field(default=None, ge=0)
    min_total_cjk: int | None = Field(default=None, ge=0)
    max_total_cjk: int | None = Field(default=None, ge=0)
    banned_literals: list[str] | None = None
    check_figure_numbers: bool | None = None
    check_ai_references: bool | None = None
    student_name: str | None = None
    require_blank_around_headings: bool | None = None
    summary_must_be_last: bool | None = None
    check_heading_style: bool | None = None
    check_image_width: bool | None = None
    allowed_image_widths_emu: list[int] | None = None
    image_width_tolerance_emu: int | None = Field(default=None, ge=0)
    body_font_pt: float | None = Field(default=None, gt=0)
    min_numbered_paragraphs: int | None = Field(default=None, ge=0)
    min_figures: int | None = Field(default=None, ge=0)
    filename_regex: str | None = None
    toc_mode: str | None = None
    render_roles: list[str] | None = None
    delivery_count: int | None = Field(default=None, ge=1)
    layout_pending_confirmation: bool | None = None
    merge_items: list[dict[str, Any]] = Field(default_factory=list)


_FILL_KEYS: tuple[str, ...] = (
    "delivery_count",
    "render_roles",
    "summary_must_be_last",
    "check_heading_style",
    "check_image_width",
    "image_width_tolerance_emu",
)


def _validate_profile_semantics(parsed: dict[str, Any]) -> None:
    pattern = parsed.get("filename_regex")
    if pattern is not None:
        try:
            re.compile(pattern)
        except re.error as exc:
            fail("PROFILE_INVALID", f"invalid filename_regex: {exc}", 2)
    toc_mode = parsed.get("toc_mode")
    if toc_mode is not None and toc_mode not in ("static", "field"):
        fail("PROFILE_INVALID", "toc_mode must be static or field when set", 2)
    headings = parsed.get("required_headings")
    if headings is not None and (
        not headings or any(not str(h).strip() for h in headings)
    ):
        fail("PROFILE_INVALID", "required_headings must be non-empty strings", 2)


def normalize_profile(
    raw: dict[str, Any], template_path: Path | None, defn: dict[str, Any]
) -> dict[str, Any]:
    """Validate a raw profile dict and apply workflow profile defaults."""
    try:
        parsed = ProfileInput.model_validate(raw).model_dump()
    except ValidationError as exc:
        fail("PROFILE_INVALID", str(exc)[:400], 2)
    _validate_profile_semantics(parsed)
    for key in _FILL_KEYS:
        if parsed.get(key) is None:
            parsed[key] = defn["profile_defaults"][key]
    parsed["template_path"] = str(template_path.resolve()) if template_path else None
    if template_path is None:
        parsed["layout_pending_confirmation"] = True
    else:
        pending = bool(parsed.get("layout_pending_confirmation"))
        parsed["layout_pending_confirmation"] = pending
    return parsed


def effective_toc_mode(state: dict[str, Any]) -> str:
    """Resolve TOC mode from profile, baseline or default static."""
    mode = state["profile"].get("toc_mode")
    if mode:
        return str(mode)
    base_mode = (state.get("baseline") or {}).get("toc_mode")
    return str(base_mode or "static")


def effective_audit_config(state: dict[str, Any]) -> AuditConfig:
    """Build AuditConfig from profile, baseline and legacy defaults."""
    p = state["profile"]
    b = state.get("baseline") or {}
    base = AuditConfig()

    def pick(key: str, fallback: _T) -> _T:
        val = p.get(key)
        return fallback if val is None else cast("_T", val)

    raw_h = (
        p.get("required_headings") or b.get("headings") or list(base.required_headings)
    )
    headings = tuple(dict.fromkeys(norm_heading(str(h)) for h in raw_h))
    sh_raw = (
        p.get("summary_heading") or b.get("summary_heading") or base.summary_heading
    )
    sp = int(
        pick(
            "summary_paragraphs", b.get("summary_paragraphs") or base.summary_paragraphs
        )
    )
    return AuditConfig(
        required_headings=headings,
        summary_heading=norm_heading(str(sh_raw)),
        summary_paragraphs=sp,
        summary_min_cjk=p.get("summary_min_cjk"),
        summary_max_cjk=p.get("summary_max_cjk"),
        banned_literals=tuple(pick("banned_literals", base.banned_literals)),
        check_figure_numbers=bool(
            pick("check_figure_numbers", base.check_figure_numbers)
        ),
        check_ai_references=bool(pick("check_ai_references", base.check_ai_references)),
        student_name=p.get("student_name"),
        require_blank_around_headings=bool(
            pick("require_blank_around_headings", base.require_blank_around_headings)
        ),
    )


__all__ = [
    "ProfileInput",
    "effective_audit_config",
    "effective_toc_mode",
    "measure_template",
    "normalize_profile",
]
