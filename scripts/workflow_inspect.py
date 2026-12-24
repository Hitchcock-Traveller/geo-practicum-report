"""Read-only status and verification queries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from workflow_deliver import compute_delivery_assessment
from workflow_evidence import stage_artifact_issues
from workflow_gates_intake import verify_evidence_list
from workflow_resume import resume_info
from workflow_spec import (
    MIN_MERGE_SOURCES,
    TERMINAL_STATUSES,
    WorkflowError,
    load_json_file,
    load_spec,
    required_outputs_for,
    sha256_file,
    stage_id_for_check,
    stage_ids,
)
from workflow_state import live_drifts, load_state


def _expected_current(state: dict[str, Any], defn: dict[str, Any]) -> str | None:
    for st in defn["stages"]:
        if state["stages"][st["id"]]["status"] not in TERMINAL_STATUSES:
            return str(st["id"])
    return None


def _safe_ev_issues(items: list[dict[str, Any]], label: str) -> list[str]:
    try:
        verify_evidence_list(items)
    except WorkflowError as exc:
        return [f"{label} integrity failed: {exc}"]
    return []


def _check_na_issues(
    state: dict[str, Any], defn: dict[str, Any], sid: str
) -> list[str]:
    mode_def = defn["modes"][state["mode"]]
    entry = state["stages"][sid]
    out: list[str] = []
    if sid not in mode_def["na_allowed_stages"] or sid in mode_def["mandatory_stages"]:
        out.append(f"n/a not allowed at {sid} in {state['mode']}")
    if not str(entry.get("reason") or "").strip():
        out.append(f"n/a missing reason at {sid}")
    evs = entry.get("evidence") or []
    out.extend(
        [f"n/a missing evidence at {sid}"]
        if not evs
        else _safe_ev_issues(evs, f"n/a {sid}")
    )
    if mode_def.get("na_requires_freeze"):
        out.extend(
            _fin_na_issues(
                state,
                defn,
                sid,
                fr_ok=bool((state.get("frozen") or {}).get("report_sha256")),
            )
        )
    return out


def _fin_na_issues(
    state: dict[str, Any], defn: dict[str, Any], sid: str, fr_ok: bool
) -> list[str]:
    out = [f"FINALIZE n/a missing frozen report hash at {sid}"] if not fr_ok else []
    acc = state.get("acceptance_evidence") or []
    out.extend(
        [f"FINALIZE n/a missing acceptance at {sid}"]
        if not acc
        else _safe_ev_issues(acc, "acceptance")
    )
    s_id = stage_id_for_check(defn, "summary_frozen_valid")
    if sid == s_id and not (state.get("frozen") or {}).get("summary_sha256"):
        out.append(f"summary freeze n/a missing summary hash at {sid}")
    return out


def _passed_artifact_issues(
    entry: dict[str, Any], sid: str, req: list[str]
) -> list[str]:
    return stage_artifact_issues(entry, req, f"passed {sid}")


def _stage_record_issues(state: dict[str, Any], defn: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    if state["current_stage"] != _expected_current(state, defn):
        issues.append("current_stage does not match stage statuses")
    seen_open = False
    for s_def in defn["stages"]:
        sid = s_def["id"]
        entry = state["stages"][sid]
        status = entry["status"]
        if status in TERMINAL_STATUSES and seen_open:
            issues.append(f"stage {sid} terminal ({status}) after unfinished stage")
        if status not in TERMINAL_STATUSES:
            seen_open = True
        elif status == "n_a":
            issues.extend(_check_na_issues(state, defn, sid))
        else:
            if not entry.get("completed_at"):
                issues.append(f"passed stage {sid} missing completed_at")
            issues.extend(
                _passed_artifact_issues(
                    entry, sid, required_outputs_for(defn, state["mode"], sid)
                )
            )
    return issues


def _manifest_file_issues(manifest: dict[str, Any]) -> list[str]:
    out = [
        f"manifest deliverable missing on disk: {d.get('path')}"
        for d in (manifest.get("deliverables") or [])
        if not Path(str(d.get("path", ""))).is_file()
        or Path(str(d.get("path", ""))).stat().st_size == 0
    ]
    out.extend(
        f"manifest pointer missing on disk: {p}"
        for p in (manifest.get("pointers") or {}).values()
        if not Path(str(p)).is_file()
    )
    return out


def _check_delivered_record(state: dict[str, Any], defn: dict[str, Any]) -> list[str]:
    del_id = stage_id_for_check(defn, "delivered_valid")
    issues: list[str] = []
    verdict = state.get("delivery_verdict")
    if verdict not in ("PASS", "CONDITIONAL"):
        issues.append(f"DELIVERED passed but delivery_verdict={verdict}")
    art = state["stages"][del_id]["artifacts"].get("delivery_manifest")
    if not art or not Path(str(art["path"])).is_file():
        return [*issues, "DELIVERED passed but delivery_manifest missing"]
    try:
        manifest = load_json_file(Path(str(art["path"])), "MANIFEST_INVALID")
    except WorkflowError as exc:
        return [*issues, f"delivery_manifest unreadable: {exc.code}"]
    if manifest.get("verdict") != verdict:
        issues.append("manifest verdict differs from state delivery_verdict")
    rp = Path(str(state["report_path"]))
    if rp.is_file() and manifest.get("report_sha256") != sha256_file(rp):
        issues.append("report hash differs from manifest report_sha256")
    issues.extend(_manifest_file_issues(manifest))
    if verdict == "PASS":
        blockers, unresolved = compute_delivery_assessment(state, defn)
        if blockers or unresolved:
            issues.append(
                f"state claims PASS but current gates fail: {blockers + unresolved}"
            )
    return issues


def verify_state(report_dir: Path) -> list[str]:
    """Return integrity issues; raise WorkflowError on corrupt state."""
    defn = load_spec()
    state = load_state(report_dir, defn)
    issues = _stage_record_issues(state, defn)
    for label, key in (
        ("evidence", "evidence"),
        ("human_evidence", "human_evidence"),
        ("acceptance", "acceptance_evidence"),
    ):
        issues.extend(_safe_ev_issues(state.get(key) or [], label))
    issues.extend(live_drifts(state))
    if (
        state["mode"] == "MERGE"
        and len(state.get("merge_sources") or []) < MIN_MERGE_SOURCES
    ):
        issues.append("MERGE sources fewer than minimum")
    if (
        state["stages"][stage_id_for_check(defn, "delivered_valid")]["status"]
        == "passed"
    ):
        issues.extend(_check_delivered_record(state, defn))
    return issues


def status_snapshot(report_dir: Path) -> dict[str, Any]:
    """Return read-only status snapshot from disk without mutating state or report."""
    defn = load_spec()
    state = load_state(report_dir, defn)
    drifts = live_drifts(state)
    rp = Path(str(state["report_path"]))
    return {
        "mode": state["mode"],
        "current_stage": state["current_stage"],
        "stage_statuses": {
            sid: state["stages"][sid]["status"] for sid in stage_ids(defn)
        },
        "drift": drifts,
        "drift_detected": bool(drifts),
        "delivery_verdict": state.get("delivery_verdict"),
        "report_path": str(rp),
        "report_exists": rp.is_file(),
        "report_sha256": sha256_file(rp) if rp.is_file() else None,
        "template_sha256": state.get("template_sha256"),
        "frozen_active": state.get("frozen") is not None,
        "layout_pending_confirmation": bool(
            state["profile"].get("layout_pending_confirmation")
        ),
        "unverified_final_claims": list(state.get("unverified_final_claims") or []),
    }


__all__ = ["resume_info", "status_snapshot", "verify_state"]
