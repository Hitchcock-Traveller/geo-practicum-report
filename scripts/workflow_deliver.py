"""Delivery verdict assessment and manifest gate handler (stage 10)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from workflow_docx import extract_summary_blocks
from workflow_gates_verify import has_human_evidence
from workflow_profile import effective_audit_config, effective_toc_mode
from workflow_spec import (
    SPEC_PATH,
    CheckContext,
    WorkflowError,
    artifacts_dir,
    fail,
    load_json_file,
    now_iso,
    save_json_atomic,
    sha256_file,
    stage_id_for_check,
    state_path,
)


def _summary_blocker(report_path: Path, summary_heading: str) -> str | None:
    if (
        report_path.suffix.lower() != ".docx"
        or not report_path.is_file()
        or report_path.stat().st_size == 0
    ):
        return "报告成品缺失或不是有效 DOCX"
    try:
        if not extract_summary_blocks(report_path, summary_heading):
            return "报告缺失总结段落"
    except WorkflowError as exc:
        return f"报告无法读取总结: {exc}"
    return None


def _audit_blockers_and_unresolved(
    state: dict[str, Any], s8: dict[str, Any]
) -> tuple[list[str], list[str]]:
    blockers: list[str] = []
    unresolved: list[str] = []
    if s8["status"] == "passed":
        art = s8["artifacts"].get("audit_result")
        if not art or not Path(art["path"]).is_file():
            blockers.append("DOCX_AUDIT 产物 audit_result 丢失")
            return blockers, unresolved
        aj = load_json_file(Path(art["path"]), "AUDIT_RESULT_INVALID")
        if aj.get("exit_code") != 0 or aj.get("errors") or aj.get("extra_errors"):
            blockers.append("DOCX_AUDIT 存在硬错误（硬错误不可交付 PASS）")
        rp = Path(str(state["report_path"]))
        if rp.is_file() and aj.get("report_sha256") != sha256_file(rp):
            blockers.append("audit_result 对应报告哈希与当前报告不一致")
        warnings = aj.get("warnings") or []
        if warnings and not str(state.get("warnings_review_note") or "").strip():
            unresolved.append(f"审计警告未经人工裁决复核（{len(warnings)} 条警告）")
    elif s8["status"] != "n_a":
        blockers.append("DOCX_AUDIT 未通过且未按模式允许记 n/a")
    return blockers, unresolved


def compute_delivery_assessment(
    state: dict[str, Any], defn: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Return (blockers, unresolved_items) for PASS/CONDITIONAL/BLOCKED verdict."""
    cfg = effective_audit_config(state)
    report_path = Path(str(state["report_path"]))
    sb = _summary_blocker(report_path, cfg.summary_heading)
    s8 = state["stages"][stage_id_for_check(defn, "docx_audit_valid")]
    s9 = state["stages"][stage_id_for_check(defn, "visual_pages_valid")]
    blockers = [sb] if sb else []
    b2, unresolved = _audit_blockers_and_unresolved(state, s8)
    blockers.extend(b2)
    if s9["status"] != "passed" or not s9["artifacts"].get("render_evidence"):
        blockers.append("渲染逐页检查未完成")
    if effective_toc_mode(state) == "static" and not has_human_evidence(
        state, "word_pagination"
    ):
        unresolved.append("静态目录 Word 实际页码人工核对证据未记录")
    if state["profile"].get("layout_pending_confirmation"):
        unresolved.append("版式/篇幅待用户确认")
    unresolved.extend(
        f"未核实最终断言: {c}" for c in (state.get("unverified_final_claims") or [])
    )
    if not has_human_evidence(state, "user_acceptance"):
        unresolved.append("用户最终接受人工证据未记录（user_acceptance）")
    return blockers, unresolved


def check_deliverable_files(
    state: dict[str, Any],
) -> tuple[list[dict[str, str]], list[str]]:
    """Collect existing non-empty deliverables with hashes and deliverable defects."""
    main_rp = Path(str(state["report_path"])).resolve()
    paths = [str(main_rp)]
    for p in state.get("deliverables") or []:
        rp = str(Path(str(p)).resolve())
        if rp not in paths:
            paths.append(rp)
    records: list[dict[str, str]] = []
    errors: list[str] = []
    p = state["profile"]
    student, pattern = p.get("student_name"), p.get("filename_regex")
    for path_str in paths:
        fp = Path(path_str)
        if not fp.is_file() or fp.stat().st_size == 0:
            errors.append(f"交付文件缺失或为空: {fp.name}")
            continue
        if student and str(student) in fp.name:
            errors.append(f"交付文件名含学生姓名: {fp.name}")
        if pattern and fp == main_rp and not re.search(str(pattern), fp.name):
            errors.append(f"报告文件名不匹配 profile.filename_regex: {fp.name}")
        records.append({"path": str(fp), "sha256": sha256_file(fp)})
    expected = int(p.get("delivery_count") or 1)
    if len(records) < expected:
        errors.append(
            f"交付数量不足: 实有 {len(records)} 份，profile 要求 {expected} 份"
        )
    return records, errors


def build_delivery_manifest(
    state: dict[str, Any],
    defn: dict[str, Any],
    verdict: str,
    blockers: list[str],
    unresolved: list[str],
) -> dict[str, Any]:
    """Build delivery manifest containing only verified existing pointers and hashes."""
    s8 = state["stages"][stage_id_for_check(defn, "docx_audit_valid")]
    s9 = state["stages"][stage_id_for_check(defn, "visual_pages_valid")]
    report_path = Path(str(state["report_path"]))
    delivs, _ = check_deliverable_files(state)
    pointers = {
        "state": str(state_path(Path(state["report_dir"])).resolve()),
        "workflow_spec": str(SPEC_PATH.resolve()),
    }
    for key, art in (
        ("audit_result", s8["artifacts"].get("audit_result")),
        ("render_evidence", s9["artifacts"].get("render_evidence")),
    ):
        if art and Path(art["path"]).is_file():
            pointers[key] = art["path"]
    la = state.get("last_audit") or {}
    return {
        "verdict": verdict,
        "mode": state["mode"],
        "report_path": str(report_path.resolve()),
        "report_sha256": sha256_file(report_path) if report_path.is_file() else None,
        "deliverables": delivs,
        "audit": {
            "exit_code": la.get("exit_code"),
            "warnings_count": la.get("warnings_count", 0),
        },
        "render_pages": s9.get("render_files", []),
        "blockers": blockers,
        "unresolved_items": unresolved,
        "pointers": pointers,
        "created_at": now_iso(),
    }


def delivered_valid(ctx: CheckContext) -> None:
    """Compute PASS/CONDITIONAL/BLOCKED, write manifest, and block on hard failures."""
    state, defn = ctx.state, ctx.defn
    blockers, unresolved = compute_delivery_assessment(state, defn)
    _, file_errors = check_deliverable_files(state)
    blockers.extend(file_errors)
    verdict = "BLOCKED" if blockers else ("CONDITIONAL" if unresolved else "PASS")
    manifest = build_delivery_manifest(state, defn, verdict, blockers, unresolved)
    out_path = artifacts_dir(Path(state["report_dir"])) / "delivery_manifest.json"
    save_json_atomic(out_path, manifest)
    stage = state["stages"][ctx.sid]
    stage["artifacts"]["delivery_manifest"] = {
        "path": str(out_path.resolve()),
        "sha256": sha256_file(out_path),
    }
    stage["delivery_verdict"] = verdict
    state["delivery_verdict"] = verdict
    if verdict == "BLOCKED":
        fail("DELIVERY_BLOCKED", "; ".join(blockers[:6]), 1, mark_blocked=True)


DELIVER_CHECKS = {"delivered_valid": delivered_valid}
