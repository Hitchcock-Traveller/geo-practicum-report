"""Machine gate handlers for stages 6-7 (review adjudication and summary freeze)."""

from __future__ import annotations

import re
from pathlib import Path

from audit_config import AuditConfig, AuditInputError, AuditReport
from report_audit import audit_document
from workflow_docx import extract_summary_blocks, read_full_text
from workflow_profile import effective_audit_config
from workflow_spec import (
    REVIEW_CATEGORIES,
    CheckContext,
    JsonValue,
    cjk_count,
    fail,
    load_json_file,
    norm_ws,
    now_iso,
    sha256_file,
    sha256_text,
)


def _check_adjudication_item(cat: str, item: JsonValue) -> None:
    if not isinstance(item, dict) or not str(item.get("issue") or "").strip():
        fail("ADJ_ITEM_INVALID", f"{cat} item missing issue", 1)
    decision = item.get("decision")
    if decision not in ("accept", "reject", "defer_user"):
        fail("ADJ_DECISION_INVALID", f"invalid decision {decision}", 1)
    if decision != "accept":
        return
    has_ev = bool(str(item.get("evidence_ref") or "").strip())
    by_user = item.get("verified_by") == "user"
    if cat == "style" and not by_user:
        fail(
            "ADJ_STYLE_NEEDS_USER",
            "accepted style preference requires verified_by=user",
            1,
        )
    if cat != "style" and not (has_ev or by_user):
        fail(
            "ADJ_UNVERIFIED_ACCEPT",
            f"accepted {cat} item lacks evidence or user approval",
            1,
        )


def adjudication_valid(ctx: CheckContext) -> None:
    """Validate review categories, evidence/user acceptance and over-deletion flags."""
    path = Path(ctx.state["stages"][ctx.sid]["artifacts"]["adjudication"]["path"])
    aj = load_json_file(path, "ADJ_INVALID")
    cats = aj.get("categories")
    if not isinstance(cats, dict) or any(
        not isinstance(cats.get(c), list) for c in REVIEW_CATEGORIES
    ):
        fail(
            "ADJ_CATEGORIES_INCOMPLETE",
            "categories must contain all five review lists",
            1,
        )
    for cat in REVIEW_CATEGORIES:
        for item in cats[cat]:
            _check_adjudication_item(cat, item)
    if aj.get("over_deletion_checked") is not True:
        fail("ADJ_OVER_DELETION_UNCHECKED", "over_deletion_checked must be true", 1)
    if aj.get("over_deleted") is not False or aj.get("coverage_intact") is not True:
        fail(
            "ADJ_OVER_DELETION_DETECTED",
            "over_deleted must be false and coverage_intact true",
            1,
        )


def summary_text_issues(
    raw_text: str, expected: int, min_cjk: int | None, max_cjk: int | None
) -> list[str]:
    """Return issues for summary text block count and optional CJK bounds."""
    issues: list[str] = []
    paras = [b.strip() for b in re.split(r"\n\s*\n", raw_text.strip()) if b.strip()]
    if len(paras) != expected:
        issues.append(f"summary paragraph blocks={len(paras)} expected={expected}")
    n = cjk_count(raw_text)
    if min_cjk is not None and n < min_cjk:
        issues.append(f"summary CJK {n} below {min_cjk}")
    if max_cjk is not None and n > max_cjk:
        issues.append(f"summary CJK {n} above {max_cjk}")
    return issues


def run_audit_safe(path: Path, cfg: AuditConfig) -> AuditReport:
    """Run audit_document mapping input errors to controlled workflow exit 2."""
    try:
        return audit_document(path, cfg)
    except AuditInputError as exc:
        fail("AUDIT_INPUT_ERROR", str(exc), 2)


def summary_frozen_valid(ctx: CheckContext) -> None:
    """Freeze summary and report hashes after verifying summary matches report."""
    st_path = Path(ctx.state["stages"][ctx.sid]["artifacts"]["summary_text"]["path"])
    try:
        raw = st_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        fail("SUMMARY_TEXT_UNREADABLE", str(exc), 2)
    cfg = effective_audit_config(ctx.state)
    issues = summary_text_issues(
        raw, cfg.summary_paragraphs, cfg.summary_min_cjk, cfg.summary_max_cjk
    )
    if issues:
        fail("SUMMARY_TEXT_INVALID", "; ".join(issues), 1)
    report_path = Path(str(ctx.state["report_path"]))
    report = run_audit_safe(report_path, cfg)
    codes = {f.code for f in report.findings}
    if (
        "SUMMARY_MISSING" in codes
        or report.metrics.summary_paragraphs != cfg.summary_paragraphs
    ):
        fail(
            "REPORT_SUMMARY_INVALID",
            "report summary missing or paragraph count mismatch",
            1,
        )
    if norm_ws(raw) not in norm_ws(read_full_text(report_path)):
        fail(
            "SUMMARY_NOT_IN_REPORT",
            "frozen summary text not found verbatim in report",
            1,
        )
    blocks = extract_summary_blocks(report_path, cfg.summary_heading)
    ctx.state["frozen"] = {
        "report_sha256": sha256_file(report_path),
        "summary_sha256": sha256_text(norm_ws("\n".join(blocks))),
        "user_text_path": str(st_path.resolve()),
        "user_text_sha256": sha256_file(st_path),
        "source": "SUMMARY_FROZEN",
        "frozen_at": now_iso(),
    }


SUMMARY_CHECKS = {
    "adjudication_valid": adjudication_valid,
    "summary_frozen_valid": summary_frozen_valid,
}
