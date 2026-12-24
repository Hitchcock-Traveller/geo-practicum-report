"""Initialization workflow logic including MERGE source and FINALIZE freeze setup."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from workflow_docx import extract_summary_blocks, measure_template
from workflow_evidence import evidence_entry
from workflow_profile import normalize_profile
from workflow_spec import (
    MIN_MERGE_SOURCES,
    WorkflowError,
    fail,
    load_json_file,
    load_spec,
    norm_ws,
    now_iso,
    sha256_file,
    sha256_text,
    stage_id_for_check,
    state_path,
)
from workflow_state import new_state, save_state


def _source_from_accepted_state(path: Path, defn: dict[str, Any]) -> bool:
    state_file = path.parent / ".geo-report" / "workflow.json"
    if not state_file.is_file():
        return False
    st = load_json_file(state_file, "MERGE_SOURCE_STATE_INVALID")
    del_id = stage_id_for_check(defn, "delivered_valid")
    stage_entry = (st.get("stages") or {}).get(del_id) or {}
    fr = st.get("frozen") or {}
    if stage_entry.get("status") != "passed" or not fr.get("report_sha256"):
        return False
    return fr["report_sha256"] == sha256_file(path)


def _ordered_source_paths(
    source_reports: list[Path], items: list[dict[str, Any]]
) -> list[Path]:
    raw_paths = [Path(p) for p in source_reports] + [
        Path(str(it["path"])) for it in items if isinstance(it, dict) and it.get("path")
    ]
    ordered: list[Path] = []
    for p in raw_paths:
        if p.resolve() not in ordered:
            ordered.append(p.resolve())
    return ordered


def _resolve_one_source(
    p: Path, items: list[dict[str, Any]], defn: dict[str, Any]
) -> dict[str, Any]:
    if not p.is_file() or p.stat().st_size == 0:
        fail("MERGE_SOURCE_MISSING", f"source report missing or empty: {p}", 2)
    digest = sha256_file(p)
    matched = next(
        (
            it
            for it in items
            if isinstance(it, dict)
            and it.get("path")
            and Path(str(it["path"])).resolve() == p
        ),
        None,
    )
    if matched is not None and matched.get("sha256"):
        accepted = matched.get("accepted") is True or matched.get("frozen") is True
        if not accepted or str(matched["sha256"]) != digest:
            fail("MERGE_SOURCE_HASH_MISMATCH", f"merge_items mismatch: {p.name}", 2)
        return {
            "path": str(p),
            "sha256": digest,
            "basis": "explicit_frozen_or_accepted",
        }
    if _source_from_accepted_state(p, defn):
        return {"path": str(p), "sha256": digest, "basis": "accepted_workflow"}
    err = WorkflowError(
        "MERGE_SOURCE_NOT_ACCEPTED",
        f"source lacks accepted state or frozen hash: {p}",
        2,
    )
    raise err


def resolve_merge_sources(
    source_reports: list[Path], profile: dict[str, Any], defn: dict[str, Any]
) -> list[dict[str, Any]]:
    """Validate MERGE sources have accepted state or explicit frozen hash."""
    items = profile.get("merge_items") or []
    ordered = _ordered_source_paths(source_reports, items)
    if len(ordered) < MIN_MERGE_SOURCES:
        fail("MERGE_SOURCES_REQUIRED", "MERGE requires at least two source reports", 2)
    return [_resolve_one_source(p, items, defn) for p in ordered]


def _init_frozen_for_finalize(
    report_path: Path, profile: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    measured = measure_template(report_path, profile)
    blocks = extract_summary_blocks(report_path, measured["summary_heading"])
    if not blocks:
        fail(
            "FINALIZE_SUMMARY_MISSING",
            "FINALIZE report has no readable summary section",
            2,
        )
    frozen = {
        "report_sha256": sha256_file(report_path),
        "summary_sha256": sha256_text(norm_ws("\n".join(blocks))),
        "user_text_path": None,
        "user_text_sha256": None,
        "source": "FINALIZE_INTAKE",
        "frozen_at": now_iso(),
    }
    return frozen, measured


def _resolve_template(opts: dict[str, Any], prof_raw: dict[str, Any]) -> Path | None:
    template = Path(opts["template"]).resolve() if opts.get("template") else None
    if template is None and prof_raw.get("template_path"):
        template = Path(str(prof_raw["template_path"])).resolve()
    if template is not None and (
        not template.is_file() or template.stat().st_size == 0
    ):
        fail("TEMPLATE_INVALID", f"template missing or empty: {template}", 2)
    return template


def _check_init_mode(report_path: Path, mode: str, defn: dict[str, Any]) -> None:
    if mode not in defn["modes"]:
        fail("MODE_INVALID", f"unknown mode {mode}", 2)
    if mode in ("REVIEW", "FINALIZE") and (
        not report_path.is_file() or report_path.stat().st_size == 0
    ):
        fail(
            "REPORT_REQUIRED_FOR_MODE",
            f"{mode} requires an existing non-empty report",
            2,
        )


def init_workflow(opts: dict[str, Any]) -> dict[str, Any]:
    """Initialize fresh workflow state; never overwrite an existing state file."""
    defn = load_spec()
    report_dir = Path(opts["report_dir"]).resolve()
    try:
        report_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        fail(
            "REPORT_DIR_CREATE_FAIL", f"cannot create report_dir {report_dir}: {exc}", 2
        )
    if state_path(report_dir).exists():
        fail("STATE_EXISTS", f"state exists at {state_path(report_dir)}; use resume", 2)
    if opts.get("report") is None:
        fail("REPORT_ARG_REQUIRED", "init requires --report target report path", 2)
    report_path = Path(opts["report"]).resolve()
    mode = opts.get("mode") or ("REVIEW" if report_path.is_file() else "DRAFT")
    _check_init_mode(report_path, mode, defn)

    prof_raw = dict(opts.get("profile") or {})
    if opts.get("merge_items"):
        prof_raw["merge_items"] = list(opts["merge_items"]) + list(
            prof_raw.get("merge_items") or []
        )
    template = _resolve_template(opts, prof_raw)
    profile = normalize_profile(prof_raw, template, defn)
    merge_sources = (
        resolve_merge_sources(opts.get("source_reports") or [], profile, defn)
        if mode == "MERGE"
        else []
    )
    state = new_state(
        {
            "report_dir": report_dir,
            "mode": mode,
            "report_path": report_path,
            "template_path": template,
            "profile": profile,
            "deliverables": opts.get("deliverables") or [],
            "merge_sources": merge_sources,
        },
        defn,
    )
    state["evidence"] = [
        evidence_entry(Path(p), "input") for p in (opts.get("evidence") or [])
    ]
    state["acceptance_evidence"] = [
        evidence_entry(Path(p), "acceptance") for p in (opts.get("acceptance") or [])
    ]
    state["human_evidence"] = [
        evidence_entry(Path(p), str(k)) for k, p in (opts.get("human_evidence") or [])
    ]
    if mode == "FINALIZE":
        state["frozen"], state["baseline"] = _init_frozen_for_finalize(
            report_path, profile
        )
    save_state(state, report_dir)
    return state
