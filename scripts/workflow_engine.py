"""Command-side workflow state machine (advance, reopen) and public re-exports."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import TYPE_CHECKING, Any

from workflow_deliver import DELIVER_CHECKS
from workflow_evidence import stage_artifact_issues
from workflow_gates_body import BODY_CHECKS
from workflow_gates_intake import merge_sources_valid, verify_evidence_list
from workflow_gates_summary import SUMMARY_CHECKS
from workflow_gates_verify import VERIFY_CHECKS
from workflow_init import init_workflow
from workflow_record import record_workflow
from workflow_spec import (
    TERMINAL_STATUSES,
    CheckContext,
    WorkflowError,
    fail,
    load_spec,
    now_iso,
    required_outputs_for,
    sha256_file,
    stage_by_id,
    stage_id_for_check,
)
from workflow_state import (
    append_event,
    apply_template_rollback,
    live_drifts,
    load_state,
    merge_stage_inputs,
    recompute_current_stage,
    reopen_stage,
    save_state,
)

if TYPE_CHECKING:
    from collections.abc import Callable

ALL_CHECKS: dict[str, Callable[[CheckContext], None]] = {
    **BODY_CHECKS,
    **SUMMARY_CHECKS,
    **VERIFY_CHECKS,
    **DELIVER_CHECKS,
}


def _check_freeze_na(state: dict[str, Any], defn: dict[str, Any], sid: str) -> None:
    fr = state.get("frozen") or {}
    if not fr.get("report_sha256"):
        fail("NA_FREEZE_REQUIRED", "FINALIZE n/a requires frozen report hash", 1)
    acc = state.get("acceptance_evidence") or []
    if not acc:
        fail(
            "NA_ACCEPTANCE_REQUIRED",
            "FINALIZE n/a requires prior acceptance evidence",
            1,
        )
    verify_evidence_list(acc)
    if sid == stage_id_for_check(defn, "summary_frozen_valid") and not fr.get(
        "summary_sha256"
    ):
        fail("NA_FREEZE_REQUIRED", "summary freeze n/a requires summary hash", 1)


def _check_recorded_na(state: dict[str, Any], defn: dict[str, Any], sid: str) -> None:
    mode_def = defn["modes"][state["mode"]]
    entry = state["stages"][sid]
    if sid not in mode_def["na_allowed_stages"] or sid in mode_def["mandatory_stages"]:
        fail("NA_NOT_ALLOWED", f"{sid} n/a not allowed in {state['mode']}", 1)
    if not str(entry.get("reason") or "").strip():
        fail("NA_REASON_REQUIRED", f"n/a at {sid} requires reason", 1)
    evs = entry.get("evidence") or []
    if not evs:
        fail("NA_EVIDENCE_REQUIRED", f"n/a at {sid} requires evidence", 1)
    verify_evidence_list(evs)
    if mode_def.get("na_requires_freeze"):
        _check_freeze_na(state, defn, sid)


def _preflight_past(state: dict[str, Any], defn: dict[str, Any]) -> None:
    seen_open = False
    for s_def in defn["stages"]:
        sid = s_def["id"]
        entry = state["stages"][sid]
        status = entry["status"]
        if status not in TERMINAL_STATUSES:
            seen_open = True
            continue
        if seen_open:
            fail("STAGE_ORDER_INTEGRITY", f"{sid} terminal after unfinished stage", 1)
        if status == "n_a":
            _check_recorded_na(state, defn, sid)
        else:
            issues = stage_artifact_issues(
                entry, required_outputs_for(defn, state["mode"], sid), f"passed {sid}"
            )
            if not entry.get("completed_at"):
                issues.append(f"passed {sid} missing completed_at")
            if issues:
                fail("PAST_ARTIFACT_INVALID", "; ".join(issues), 1)


def _preflight_advance(
    state: dict[str, Any], defn: dict[str, Any], report_dir: Path
) -> None:
    if state["mode"] == "MERGE":
        merge_sources_valid(
            CheckContext(
                state=state, sid="", stage_def={}, required_outputs=(), defn=defn
            )
        )
    tpl = state.get("template_path")
    if tpl:
        tp = Path(str(tpl))
        if not tp.is_file():
            fail("TEMPLATE_MISSING", f"template file missing: {tp}", 2)
        if sha256_file(tp) != state["template_sha256"]:
            apply_template_rollback(state, report_dir, defn)
            fail(
                "TEMPLATE_ROLLBACK",
                "模板哈希变化：已退回 TEMPLATE_BASELINE 重测基线",
                1,
            )
    frozen_drifts = [d for d in live_drifts(state) if d.startswith("FROZEN_")]
    if frozen_drifts:
        fail("DRIFT_FROZEN", "; ".join(frozen_drifts) + "（已阻断，须显式 reopen）", 1)
    _preflight_past(state, defn)


def advance_workflow(opts: dict[str, Any]) -> dict[str, Any]:
    """Advance current stage only; fail closed on order, drift and gates."""
    defn = load_spec()
    report_dir = Path(opts["report_dir"]).resolve()
    state = load_state(report_dir, defn)
    _preflight_advance(state, defn, report_dir)
    cur = state["current_stage"]
    if cur is None:
        fail("WORKFLOW_COMPLETED", "all stages completed; use reopen to revise", 1)
    if opts.get("stage") is not None and opts["stage"] != cur:
        fail(
            "STAGE_ORDER_VIOLATION",
            f"cannot jump to {opts['stage']}; current is {cur}",
            1,
        )

    work = copy.deepcopy(state)
    st_def = stage_by_id(defn, cur)
    merge_stage_inputs(work, cur, opts)
    stage = work["stages"][cur]
    if opts.get("na"):
        _check_recorded_na(work, defn, cur)
        stage.update(
            {
                "status": "n_a",
                "artifacts": {},
                "completed_at": now_iso(),
                "last_error": "",
            }
        )
        recompute_current_stage(work, defn)
        append_event(work, "n_a", cur)
        save_state(work, report_dir)
        return work

    ctx = CheckContext(
        state=work,
        sid=cur,
        stage_def=st_def,
        required_outputs=tuple(required_outputs_for(defn, work["mode"], cur)),
        defn=defn,
    )
    try:
        for check_name in st_def["machine_checks"]:
            handler = ALL_CHECKS.get(check_name)
            if handler is None:
                fail(
                    "SPEC_INVALID_CHECK", f"unregistered machine check {check_name}", 2
                )
            handler(ctx)
    except WorkflowError as exc:
        if exc.mark_blocked:
            stage.update(
                {"status": "blocked", "last_error": str(exc), "updated_at": now_iso()}
            )
            work["delivery_verdict"] = work.get("delivery_verdict") or "BLOCKED"
            recompute_current_stage(work, defn)
            append_event(work, "blocked", f"{cur}: {exc}")
            save_state(work, report_dir)
        raise

    stage.update(
        {
            "status": "passed",
            "completed_at": now_iso(),
            "updated_at": now_iso(),
            "last_error": "",
        }
    )
    recompute_current_stage(work, defn)
    append_event(work, "advance", cur)
    save_state(work, report_dir)
    return work


def reopen_workflow(opts: dict[str, Any]) -> dict[str, Any]:
    """Explicitly reopen a stage and all later stages with a recorded reason."""
    defn = load_spec()
    report_dir = Path(opts["report_dir"]).resolve()
    state = load_state(report_dir, defn)
    stage_id = str(opts.get("stage") or "")
    stage_by_id(defn, stage_id)
    reopen_stage(state, defn, stage_id, str(opts.get("reason") or ""))
    save_state(state, report_dir)
    return state


__all__ = ["advance_workflow", "init_workflow", "record_workflow", "reopen_workflow"]
