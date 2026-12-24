"""Profile-driven layout checks for DOCX audit."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from workflow_docx import (
    extract_summary_blocks,
    load_docx,
    measure_template,
    read_paragraphs,
)
from workflow_spec import norm_ws

if TYPE_CHECKING:
    from pathlib import Path

    from docx.document import Document as DocumentClass

    from audit_config import AuditConfig

FONT_PT_TOL: float = 0.1


def _summary_end_errors(report_path: Path, cfg: AuditConfig) -> list[str]:
    non_h = [t for t, is_h in read_paragraphs(report_path) if not is_h]
    s_blocks = extract_summary_blocks(report_path, cfg.summary_heading)
    if not s_blocks or not non_h or norm_ws(non_h[-1]) != norm_ws(s_blocks[-1]):
        return ["SUMMARY_END_MISMATCH: last paragraph is not summary ending"]
    return []


def _style_errors(
    base_styles: dict[str, Any], rep_styles: dict[str, Any], headings: tuple[str, ...]
) -> list[str]:
    if not base_styles:
        return []
    return [
        f"HEADING_STYLE_MISMATCH: {h} style {rep_styles[h]} != {base_styles[h]}"
        for h in headings
        if h in base_styles and h in rep_styles and base_styles[h] != rep_styles[h]
    ]


def _width_errors(doc: DocumentClass, allowed: list[int], tol: int) -> list[str]:
    if not allowed:
        return []
    bad = [
        int(s.width)
        for s in doc.inline_shapes
        if s.width and not any(abs(int(s.width) - int(a)) <= tol for a in allowed)
    ]
    return [f"IMAGE_WIDTH_MISMATCH: {bad} not in {allowed}"] if bad else []


def _font_pt_errors(doc: DocumentClass, target_pt: float) -> list[str]:
    mismatches = 0
    for para in doc.paragraphs:
        if para.style is not None and str(para.style.name or "").startswith("Heading"):
            continue
        for r in para.runs:
            if (
                r.font.size is not None
                and abs(r.font.size.pt - target_pt) > FONT_PT_TOL
            ):
                mismatches += 1
    return (
        [f"BODY_FONT_PT_MISMATCH: {mismatches} runs != {target_pt}pt"]
        if mismatches
        else []
    )


def _numbering_errors(state: dict[str, Any], m_report: dict[str, Any]) -> list[str]:
    min_num = state["profile"].get("min_numbered_paragraphs")
    if min_num is not None and int(m_report["numbered_paragraphs"]) < int(min_num):
        return [f"NUMBERING_TOO_FEW: {m_report['numbered_paragraphs']} < {min_num}"]
    return []


def layout_errors(
    state: dict[str, Any], report_path: Path, cfg: AuditConfig
) -> list[str]:
    """Evaluate profile-configured DOCX layout checks and return error strings."""
    p, base = state["profile"], (state.get("baseline") or {})
    m_report = measure_template(report_path, {"summary_heading": cfg.summary_heading})
    errs = (
        _summary_end_errors(report_path, cfg)
        if p.get("summary_must_be_last", True)
        else []
    )
    if p.get("check_heading_style", True):
        errs.extend(
            _style_errors(
                base.get("heading_styles") or {},
                m_report["heading_styles"],
                cfg.required_headings,
            )
        )
    if p.get("check_image_width", True):
        allowed = (
            p.get("allowed_image_widths_emu") or base.get("image_widths_emu") or []
        )
        tol = int(p.get("image_width_tolerance_emu") or 0)
        errs.extend(_width_errors(load_docx(report_path), allowed, tol))
    if p.get("body_font_pt") is not None:
        errs.extend(_font_pt_errors(load_docx(report_path), float(p["body_font_pt"])))
    errs.extend(_numbering_errors(state, m_report))
    return errs
