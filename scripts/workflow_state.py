"""Persistent workflow state schema, loading, drift and stage resets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from workflow_docx import extract_summary_blocks
from workflow_evidence import evidence_entry, merge_stage_inputs, upsert_evidence
from workflow_profile import effective_audit_config
from workflow_spec import (
    SCHEMA_NAME,
    SCHEMA_VERSION,
    TERMINAL_STATUSES,
    VALID_STATUSES,
    WorkflowError,
    fail,
    norm_ws,
    now_iso,
    save_json_atomic,
    sha256_file,
    sha256_text,
    spec_sha256,
    stage_by_id,
    stage_id_for_check,
    stage_ids,
    state_path,
)

_REQUIRED_TOP: tuple[str, ...] = (
    "schema",
    "schema_version",
    "workflow_version",
    "workflow_sha256",
    "mode",
    "report_dir",
    "report_path",
    "profile",
    "stages",
    "current_stage",
    "created_at",
)


def fresh_stage_entry() -> dict[str, Any]:
    """Return a clean pending stage record."""
    return {
        "status": "pending",
        "artifacts": {},
        "evidence": [],
        "reason": "",
        "completed_at": None,
        "updated_at": None,
        "last_error": "",
    }


def append_event(state: dict[str, Any], event: str, detail: str) -> None:
    """Append an event to the audit trail."""
    state["events"].append({"event": event, "detail": detail, "at": now_iso()})


def recompute_current_stage(state: dict[str, Any], defn: dict[str, Any]) -> None:
    """Set current_stage to the first non-terminal stage or None."""
    for st in defn["stages"]:
        if state["stages"][st["id"]]["status"] not in TERMINAL_STATUSES:
            state["current_stage"] = st["id"]
            return
    state["current_stage"] = None


def new_state(opts: dict[str, Any], defn: dict[str, Any]) -> dict[str, Any]:
    """Create a new workflow state dictionary (not yet saved)."""
    template: Path | None = opts.get("template_path")
    now = now_iso()
    sids = stage_ids(defn)
    return {
        "schema": SCHEMA_NAME,
        "schema_version": SCHEMA_VERSION,
        "workflow_version": defn["workflow_version"],
        "workflow_sha256": spec_sha256(),
        "mode": opts["mode"],
        "report_dir": str(Path(opts["report_dir"]).resolve()),
        "report_path": str(Path(opts["report_path"]).resolve()),
        "template_path": str(template.resolve()) if template else None,
        "template_sha256": sha256_file(template) if template else None,
        "profile": opts["profile"],
        "evidence": [],
        "human_evidence": [],
        "deliverables": [str(Path(p).resolve()) for p in opts.get("deliverables", [])],
        "unverified_final_claims": [],
        "warnings_review_note": "",
        "merge_sources": list(opts.get("merge_sources", [])),
        "acceptance_evidence": list(opts.get("acceptance_evidence", [])),
        "frozen": opts.get("frozen"),
        "current_stage": sids[0],
        "stages": {sid: fresh_stage_entry() for sid in sids},
        "baseline": {},
        "delivery_verdict": None,
        "events": [{"event": "init", "detail": opts["mode"], "at": now}],
        "created_at": now,
        "updated_at": now,
    }


def save_state(state: dict[str, Any], report_dir: Path) -> None:
    """Persist state JSON atomically inside report_dir/.geo-report only."""
    state["updated_at"] = now_iso()
    save_json_atomic(state_path(report_dir), state)


def _read_state_raw(report_dir: Path) -> dict[str, Any]:
    if not report_dir.is_dir():
        fail("REPORT_DIR_MISSING", f"report_dir not found: {report_dir}", 2)
    sp = state_path(report_dir)
    if not sp.is_file():
        fail("STATE_MISSING", f"workflow state not found: {sp}", 2)
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        fail("STATE_CORRUPT", f"state file is not valid UTF-8 JSON: {exc}", 2)
    if not isinstance(data, dict) or any(k not in data for k in _REQUIRED_TOP):
        fail("STATE_CORRUPT", "state missing required top-level fields", 2)
    return data


def _check_state_meta(
    data: dict[str, Any], report_dir: Path, defn: dict[str, Any]
) -> None:
    if data["schema"] != SCHEMA_NAME or data["schema_version"] != SCHEMA_VERSION:
        fail("WORKFLOW_VERSION_MISMATCH", "state schema version differs from spec", 2)
    if data["workflow_version"] != defn["workflow_version"]:
        fail("WORKFLOW_VERSION_MISMATCH", "state workflow_version differs from spec", 2)
    if data["workflow_sha256"] != spec_sha256():
        fail(
            "WORKFLOW_HASH_MISMATCH", "state workflow_sha256 differs from spec file", 2
        )
    if data["mode"] not in defn["modes"] or not isinstance(data["profile"], dict):
        fail("STATE_CORRUPT", "state mode or profile invalid", 2)
    stages = data["stages"]
    if not isinstance(stages, dict) or set(stages) != set(stage_ids(defn)):
        fail("STATE_CORRUPT", "state stages keys do not match spec", 2)
    for sid, entry in stages.items():
        if not isinstance(entry, dict) or entry.get("status") not in VALID_STATUSES:
            fail("STATE_CORRUPT", f"invalid status for stage {sid}", 2)
    if Path(str(data["report_dir"])).resolve() != report_dir.resolve():
        fail("REPORT_DIR_MISMATCH", "state report_dir does not match --report-dir", 2)


def load_state(report_dir: Path, defn: dict[str, Any]) -> dict[str, Any]:
    """Load and structurally/version-validate workflow.json from disk."""
    data = _read_state_raw(report_dir)
    _check_state_meta(data, report_dir, defn)
    return data


def _frozen_drift(state: dict[str, Any]) -> list[str]:
    fr = state.get("frozen")
    if not fr:
        return []
    out: list[str] = []
    rp = Path(str(state["report_path"]))
    if not rp.is_file():
        return ["FROZEN_REPORT_MISSING: 冻结报告文件丢失"]
    if sha256_file(rp) != fr["report_sha256"]:
        out.append("FROZEN_REPORT_CHANGED: 冻结后报告文件哈希变化")
    try:
        cfg = effective_audit_config(state)
        blocks = extract_summary_blocks(rp, cfg.summary_heading)
        if sha256_text(norm_ws("\n".join(blocks))) != fr["summary_sha256"]:
            out.append("FROZEN_SUMMARY_CHANGED: 报告内总结文本与冻结总结不一致")
    except WorkflowError as exc:
        out.append(f"FROZEN_SUMMARY_UNREADABLE: {exc}")
    utp = fr.get("user_text_path")
    if utp:
        up = Path(str(utp))
        if not up.is_file() or sha256_file(up) != fr.get("user_text_sha256"):
            out.append("FROZEN_USER_TEXT_CHANGED: 用户冻结文本文件发生变化")
    return out


def _merge_source_drifts(state: dict[str, Any]) -> list[str]:
    if state["mode"] != "MERGE":
        return []
    out = []
    for ms in state["merge_sources"]:
        mp = Path(ms["path"])
        if not mp.is_file() or sha256_file(mp) != ms["sha256"]:
            out.append(f"MERGE_SOURCE_CHANGED: 源报告变化或丢失 {mp.name}")
    return out


def live_drifts(state: dict[str, Any]) -> list[str]:
    """Compute live template/frozen/MERGE-source drifts without mutating state."""
    drifts: list[str] = []
    tp = state.get("template_path")
    if tp:
        path = Path(str(tp))
        if not path.is_file():
            drifts.append("TEMPLATE_MISSING: 模板文件丢失")
        elif sha256_file(path) != state["template_sha256"]:
            drifts.append("TEMPLATE_CHANGED: 模板文件哈希发生变化")
    drifts.extend(_frozen_drift(state))
    drifts.extend(_merge_source_drifts(state))
    return drifts


def _reset_stages_from(state: dict[str, Any], defn: dict[str, Any], order: int) -> None:
    for st_def in defn["stages"]:
        if int(st_def["order"]) >= order:
            state["stages"][st_def["id"]] = fresh_stage_entry()


def apply_template_rollback(
    state: dict[str, Any], report_dir: Path, defn: dict[str, Any]
) -> None:
    """Roll state back to template baseline after template hash change and save."""
    b_id = stage_id_for_check(defn, "template_baseline_valid")
    b_order = int(stage_by_id(defn, b_id)["order"])
    _reset_stages_from(state, defn, b_order)
    state["template_sha256"] = sha256_file(Path(state["template_path"]))
    state["baseline"] = {}
    state["frozen"] = None
    state["delivery_verdict"] = None
    recompute_current_stage(state, defn)
    append_event(state, "template_rollback", f"模板哈希变化，退回 {b_id} 重测")
    save_state(state, report_dir)


def reopen_stage(
    state: dict[str, Any], defn: dict[str, Any], stage_id: str, reason: str
) -> None:
    """Reopen target and later stages; clears freeze only when target <= summary."""
    if not reason.strip():
        fail("REOPEN_REASON_REQUIRED", "reopen requires a non-empty reason", 2)
    target_order = int(stage_by_id(defn, stage_id)["order"])
    s_id = stage_id_for_check(defn, "summary_frozen_valid")
    s_order = int(stage_by_id(defn, s_id)["order"])
    _reset_stages_from(state, defn, target_order)
    if target_order <= s_order:
        state["frozen"] = None
    state["delivery_verdict"] = None
    recompute_current_stage(state, defn)
    append_event(state, "reopen", f"{stage_id}: {reason}")


__all__ = [
    "append_event",
    "apply_template_rollback",
    "evidence_entry",
    "fresh_stage_entry",
    "live_drifts",
    "load_state",
    "merge_stage_inputs",
    "new_state",
    "recompute_current_stage",
    "reopen_stage",
    "save_state",
    "upsert_evidence",
]
