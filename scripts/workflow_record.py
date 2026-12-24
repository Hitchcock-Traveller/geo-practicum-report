"""Record command logic (attach evidence and metadata without advancing)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from workflow_evidence import evidence_entry
from workflow_spec import TERMINAL_STATUSES, fail, load_spec, stage_by_id
from workflow_state import (
    append_event,
    load_state,
    merge_stage_inputs,
    save_state,
    upsert_evidence,
)


def _record_lists(state: dict[str, Any], opts: dict[str, Any]) -> None:
    for p in opts.get("deliverables") or []:
        rp = Path(p).resolve()
        if not rp.is_file() or rp.stat().st_size == 0:
            fail("DELIVERABLE_INVALID", f"deliverable file missing: {rp}", 2)
        if str(rp) not in state["deliverables"]:
            state["deliverables"].append(str(rp))
    upsert_evidence(
        state["acceptance_evidence"],
        [evidence_entry(Path(p), "acceptance") for p in (opts.get("acceptance") or [])],
    )
    for claim in opts.get("unverified_claims") or []:
        text = str(claim).strip()
        if text and text not in state["unverified_final_claims"]:
            state["unverified_final_claims"].append(text)
    resolve = {str(c).strip() for c in (opts.get("resolve_claims") or [])}
    state["unverified_final_claims"] = [
        c for c in state["unverified_final_claims"] if c not in resolve
    ]


def _record_target_report(state: dict[str, Any], opts: dict[str, Any]) -> None:
    if opts.get("report") is None:
        return
    if state.get("frozen"):
        fail(
            "FROZEN_REPORT_LOCKED",
            "report target locked after freeze; reopen required",
            1,
        )
    rp = Path(opts["report"]).resolve()
    if not rp.is_file() or rp.stat().st_size == 0:
        fail("REPORT_MISSING", f"--report file missing: {rp}", 2)
    state["report_path"] = str(rp)


def record_workflow(opts: dict[str, Any]) -> dict[str, Any]:
    """Record evidence or artifacts without advancing or modifying report files."""
    defn = load_spec()
    report_dir = Path(opts["report_dir"]).resolve()
    state = load_state(report_dir, defn)
    if state["current_stage"] is None:
        fail("WORKFLOW_COMPLETED", "workflow completed; reopen before recording", 1)
    _record_target_report(state, opts)
    target_sid = str(opts.get("stage") or state["current_stage"])
    stage_by_id(defn, target_sid)
    closed = state["stages"][target_sid]["status"] in TERMINAL_STATUSES
    touches_stage = bool(
        opts.get("artifacts") or (opts.get("evidence") and opts.get("stage"))
    )
    if touches_stage and closed:
        fail("STAGE_CLOSED_REOPEN_FIRST", f"stage {target_sid} closed; reopen first", 1)
    merge_stage_inputs(state, target_sid, opts)
    _record_lists(state, opts)
    append_event(state, "record", f"stage={target_sid}")
    save_state(state, report_dir)
    return state
