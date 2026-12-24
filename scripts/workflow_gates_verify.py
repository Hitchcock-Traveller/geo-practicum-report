"""Machine gate handlers for stages 8-9 (DOCX audit and visual page checks)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from workflow_gates_summary import run_audit_safe
from workflow_layout import layout_errors
from workflow_profile import effective_audit_config, effective_toc_mode
from workflow_spec import (
    CheckContext,
    JsonValue,
    artifacts_dir,
    fail,
    load_json_file,
    now_iso,
    save_json_atomic,
    sha256_file,
)


def has_human_evidence(state: dict[str, Any], kind: str) -> bool:
    """Return True only if an explicit human evidence file exists and matches hash."""
    for he in state.get("human_evidence") or []:
        if he.get("kind") == kind:
            p = Path(str(he.get("path") or ""))
            if p.is_file() and sha256_file(p) == he.get("sha256"):
                return True
    return False


def docx_audit_valid(ctx: CheckContext) -> None:
    """Run report_audit on DOCX plus profile gates, keeping warning semantics."""
    report_path = Path(str(ctx.state["report_path"]))
    if (
        report_path.suffix.lower() != ".docx"
        or not report_path.is_file()
        or report_path.stat().st_size == 0
    ):
        fail(
            "AUDIT_REQUIRES_DOCX",
            f"DOCX_AUDIT requires existing .docx: {report_path}",
            1,
        )
    cfg, p = effective_audit_config(ctx.state), ctx.state["profile"]
    rep = run_audit_safe(report_path, cfg)
    extra_errors = layout_errors(ctx.state, report_path, cfg)
    min_fig = p.get("min_figures")
    if min_fig is not None and rep.metrics.figures < int(min_fig):
        extra_errors.append(f"FIGURES_BELOW_MIN: {rep.metrics.figures} < {min_fig}")
    pattern = p.get("filename_regex")
    if pattern and not re.search(str(pattern), report_path.name):
        extra_errors.append(f"FILENAME_REGEX_MISMATCH: {report_path.name} != {pattern}")

    errors = [
        {"code": f.code, "message": f.message} for f in rep.findings if not f.warning
    ]
    warnings = [
        {"code": f.code, "message": f.message} for f in rep.findings if f.warning
    ]
    out_json = artifacts_dir(Path(ctx.state["report_dir"])) / "docx_audit_result.json"
    save_json_atomic(
        out_json,
        {
            "report_path": str(report_path.resolve()),
            "report_sha256": sha256_file(report_path),
            "exit_code": rep.exit_code,
            "passed": rep.passed,
            "errors": errors,
            "warnings": warnings,
            "metrics": {
                "total_cjk": rep.metrics.total_cjk,
                "summary_cjk": rep.metrics.summary_cjk,
                "summary_paragraphs": rep.metrics.summary_paragraphs,
                "figures": rep.metrics.figures,
            },
            "extra_errors": extra_errors,
            "audited_at": now_iso(),
        },
    )
    stage = ctx.state["stages"][ctx.sid]
    stage["artifacts"]["audit_result"] = {
        "path": str(out_json.resolve()),
        "sha256": sha256_file(out_json),
    }
    ctx.state["last_audit"] = {
        "exit_code": rep.exit_code,
        "warnings_count": len(warnings),
        "errors_count": len(errors),
        "extra_errors": extra_errors,
        "path": str(out_json.resolve()),
    }
    if rep.exit_code != 0:
        fail(
            "AUDIT_HARD_ERRORS",
            f"report_audit hard errors: {[e['code'] for e in errors]}",
            1,
        )
    if extra_errors:
        fail("DOCX_PROFILE_CHECK_FAILED", "; ".join(extra_errors[:6]), 1)


def _collect_render_files(pages: list[JsonValue]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in pages:
        if not isinstance(p, dict):
            fail("RENDER_PAGE_INVALID", "each page entry must be an object", 1)
        role = p.get("role")
        if not isinstance(role, str) or not role.strip():
            fail("RENDER_PAGE_INVALID", "each page entry needs non-empty role", 1)
        pn = p.get("page_number")
        if not isinstance(pn, int) or isinstance(pn, bool) or pn < 1:
            fail("RENDER_PAGE_NUMBER_INVALID", "page_number must be integer >=1", 1)
        if (
            p.get("inspected") is not True
            or not str(p.get("observed_note") or "").strip()
        ):
            fail(
                "RENDER_NOT_INSPECTED",
                "each page needs inspected=true and observed_note",
                1,
            )
        ip = Path(str(p.get("image_path") or ""))
        if not ip.is_file() or ip.stat().st_size == 0:
            fail("RENDER_IMAGE_MISSING", f"rendered page image missing: {ip}", 1)
        out.append(
            {
                "role": role,
                "page_number": pn,
                "image_path": str(ip.resolve()),
                "sha256": sha256_file(ip),
            }
        )
    return out


def visual_pages_valid(ctx: CheckContext) -> None:
    """Verify rendered pages per role, inspection records and human page evidence."""
    report_path = Path(str(ctx.state["report_path"]))
    if not report_path.is_file() or report_path.stat().st_size == 0:
        fail("REPORT_MISSING", "report missing before visual page verification", 1)
    stage = ctx.state["stages"][ctx.sid]
    rj = load_json_file(
        Path(stage["artifacts"]["render_evidence"]["path"]), "RENDER_INVALID"
    )
    pages = rj.get("pages")
    if not isinstance(pages, list) or not pages:
        fail("RENDER_PAGES_EMPTY", "render_evidence.pages must be non-empty", 1)
    seen = {str(p.get("role")) for p in pages if isinstance(p, dict)}
    missing = [r for r in ctx.state["profile"]["render_roles"] if r not in seen]
    if missing:
        fail("RENDER_ROLE_MISSING", f"render roles not covered: {missing}", 1)
    stage["render_files"] = _collect_render_files(pages)
    stage["render_summary"] = {
        "renderer": rj.get("renderer", ""),
        "renderer_reported_pages": rj.get("renderer_reported_pages"),
        "note": "总页数自报值仅记录不作判据，以逐页渲染文件与检查记录为准",
    }
    if effective_toc_mode(ctx.state) == "static" and not has_human_evidence(
        ctx.state, "word_pagination"
    ):
        fail(
            "WORD_PAGINATION_EVIDENCE_REQUIRED",
            "static TOC requires word_pagination evidence",
            1,
        )
    if "toc_recalc" in ctx.required_outputs:
        tj = load_json_file(
            Path(stage["artifacts"]["toc_recalc"]["path"]), "TOC_RECALC_INVALID"
        )
        t_pages = tj.get("pages")
        if (
            tj.get("recalculated") is not True
            or not isinstance(t_pages, list)
            or not t_pages
        ):
            fail("TOC_RECALC_INVALID", "MERGE requires toc_recalc with pages", 1)


VERIFY_CHECKS = {
    "docx_audit_valid": docx_audit_valid,
    "visual_pages_valid": visual_pages_valid,
}
