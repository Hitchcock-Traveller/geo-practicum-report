"""Shared and intake-stage machine check handlers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, TypeGuard

from workflow_spec import (
    MIN_MERGE_SOURCES,
    CheckContext,
    JsonValue,
    fail,
    load_json_file,
    sha256_file,
)


def verify_evidence_list(evs: list[dict[str, Any]]) -> None:
    """Check each evidence reference points to an existing file with matching hash."""
    for ev in evs:
        p = Path(str(ev.get("path", "")))
        if not p.is_file() or sha256_file(p) != ev.get("sha256"):
            fail("EVIDENCE_CHANGED_OR_MISSING", f"evidence hash mismatch: {p}", 1)


def nonempty_str(val: JsonValue) -> TypeGuard[str]:
    """Type guard for non-empty stripped strings."""
    return isinstance(val, str) and bool(val.strip())


def nonempty_str_list(val: JsonValue) -> TypeGuard[list[str]]:
    """Type guard for non-empty lists of non-empty strings."""
    return isinstance(val, list) and bool(val) and all(nonempty_str(x) for x in val)


def artifacts_exist(ctx: CheckContext) -> None:
    """Verify required and staged artifact files exist, non-empty and hashed."""
    stage = ctx.state["stages"][ctx.sid]
    paths = {k: Path(str(v["path"])) for k, v in stage["artifacts"].items()}
    for key, src_field in (ctx.stage_def.get("auto_artifacts") or {}).items():
        paths[str(key)] = Path(str(ctx.state[src_field]))
    for key in ctx.required_outputs:
        if key not in paths:
            fail("MISSING_ARTIFACT", f"missing artifact key {key} for {ctx.sid}", 1)
    verified: dict[str, dict[str, str]] = {}
    for key, p in paths.items():
        if not p.is_file() or p.stat().st_size == 0:
            fail("ARTIFACT_MISSING_OR_EMPTY", f"artifact {key} missing/empty: {p}", 1)
        rp = p.resolve()
        verified[key] = {"path": str(rp), "sha256": sha256_file(rp)}
    stage["artifacts"] = verified


def stage_evidence_valid(ctx: CheckContext) -> None:
    """Verify stage has attached evidence files matching their recorded hashes."""
    evs = ctx.state["stages"][ctx.sid]["evidence"]
    if not evs:
        fail("EVIDENCE_REQUIRED", f"{ctx.sid} requires attached evidence files", 1)
    verify_evidence_list(evs)


def report_exists(ctx: CheckContext) -> None:
    """Verify target report exists and is non-empty."""
    rp = Path(str(ctx.state["report_path"]))
    if not rp.is_file() or rp.stat().st_size == 0:
        fail("REPORT_MISSING", f"target report missing or empty: {rp}", 1)


def merge_sources_valid(ctx: CheckContext) -> None:
    """Verify MERGE source reports match their recorded accepted/frozen hashes."""
    state = ctx.state
    if state["mode"] != "MERGE":
        return
    srcs = state.get("merge_sources") or []
    if len(srcs) < MIN_MERGE_SOURCES:
        fail("MERGE_SOURCES_REQUIRED", "MERGE needs at least two source reports", 1)
    for ms in srcs:
        p = Path(ms["path"])
        if not p.is_file() or sha256_file(p) != ms["sha256"]:
            fail("MERGE_SOURCE_CHANGED", f"source report changed or missing: {p}", 1)


def _software_set(raw: JsonValue) -> set[str]:
    if isinstance(raw, str) and raw.strip():
        return {raw.strip()}
    if isinstance(raw, list):
        return {x.strip() for x in raw if isinstance(x, str) and x.strip()}
    return set()


def intake_record_valid(ctx: CheckContext) -> None:
    """Validate intake record locks mode, domain, software, scope and user rules."""
    state, prof = ctx.state, ctx.state["profile"]
    art = state["stages"][ctx.sid]["artifacts"]["intake_record"]
    data = load_json_file(Path(art["path"]), "INTAKE_INVALID")
    if data.get("mode") != state["mode"]:
        fail("INTAKE_MODE_MISMATCH", "intake_record.mode differs from state mode", 1)
    domain = data.get("domain")
    if not nonempty_str(domain):
        fail("INTAKE_DOMAIN_REQUIRED", "intake_record.domain must be non-empty", 1)
    p_domain = str(prof.get("domain") or "").strip()
    if p_domain and p_domain != domain.strip():
        fail(
            "INTAKE_PROFILE_MISMATCH", "intake domain conflicts with profile.domain", 1
        )
    prof["domain"] = domain.strip()
    sw_set = _software_set(data.get("software"))
    if not sw_set:
        fail("INTAKE_SOFTWARE_REQUIRED", "intake_record.software must be non-empty", 1)
    p_sw = set(prof.get("software") or [])
    if p_sw and p_sw != sw_set:
        fail("INTAKE_SOFTWARE_MISMATCH", "intake software conflicts with profile", 1)
    scope = data.get("delivery_scope")
    scope_ok = nonempty_str(scope) or nonempty_str_list(scope)
    if not scope_ok or not nonempty_str_list(data.get("rules_sources")):
        fail(
            "INTAKE_SCOPE_OR_RULES", "delivery_scope and rules_sources are required", 1
        )
    if state["template_path"] is None and not prof.get("layout_pending_confirmation"):
        fail("LAYOUT_PENDING_FLAG_REQUIRED", "no-template intake must mark pending", 1)


INTAKE_CHECKS = {
    "artifacts_exist": artifacts_exist,
    "stage_evidence_valid": stage_evidence_valid,
    "report_exists": report_exists,
    "merge_sources_valid": merge_sources_valid,
    "intake_record_valid": intake_record_valid,
}
