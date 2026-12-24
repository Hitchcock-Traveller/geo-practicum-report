"""Evidence entries and stage input merging helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from workflow_spec import fail, now_iso, sha256_file


def evidence_entry(
    path: Path, kind: str = "evidence", note: str = ""
) -> dict[str, Any]:
    """Build a verified evidence reference for an existing non-empty file."""
    rp = path.resolve()
    if not rp.is_file() or rp.stat().st_size == 0:
        fail("EVIDENCE_FILE_INVALID", f"evidence file missing or empty: {path}", 1)
    return {
        "path": str(rp),
        "sha256": sha256_file(rp),
        "kind": kind,
        "note": note,
        "recorded_at": now_iso(),
    }


def upsert_evidence(
    target: list[dict[str, Any]], entries: list[dict[str, Any]], by_kind: bool = False
) -> None:
    """Insert or update evidence entries keyed by path (or kind+path)."""
    for entry in entries:
        key = (entry["kind"], entry["path"]) if by_kind else entry["path"]
        for i, old in enumerate(target):
            old_key = (old["kind"], old["path"]) if by_kind else old["path"]
            if old_key == key:
                target[i] = entry
                break
        else:
            target.append(entry)


def stage_artifact_issues(
    entry: dict[str, Any], req: list[str] | tuple[str, ...], label: str
) -> list[str]:
    """Return integrity issues for recorded artifacts (existence, size, sha256)."""
    arts = entry.get("artifacts") or {}
    issues = [f"{label} missing artifact key {k}" for k in req if k not in arts]
    for key, art in arts.items():
        p = Path(str(art.get("path", "")))
        if not p.is_file() or p.stat().st_size == 0:
            issues.append(f"{label} artifact file missing/empty: {key}")
        elif not art.get("sha256") or sha256_file(p) != art.get("sha256"):
            issues.append(f"{label} artifact sha256 mismatch (tampered): {key}")
    for rf in entry.get("render_files") or []:
        rp = Path(str(rf.get("image_path", "")))
        if not rp.is_file() or sha256_file(rp) != rf.get("sha256"):
            issues.append(f"{label} rendered page image changed/missing: {rp.name}")
    return issues


def merge_stage_inputs(state: dict[str, Any], sid: str, opts: dict[str, Any]) -> None:
    """Merge CLI-supplied artifacts, evidence, human evidence and notes into state."""
    st = state["stages"][sid]
    for key, p in opts.get("artifacts") or []:
        rp = Path(p).resolve()
        if not rp.is_file() or rp.stat().st_size == 0:
            fail(
                "ARTIFACT_MISSING_OR_EMPTY", f"artifact {key} missing or empty: {rp}", 1
            )
        st["artifacts"][str(key)] = {"path": str(rp), "sha256": sha256_file(rp)}
    ev_entries = [
        evidence_entry(Path(p), "evidence") for p in (opts.get("evidence") or [])
    ]
    upsert_evidence(state["evidence"], ev_entries)
    upsert_evidence(st["evidence"], ev_entries)
    he_entries = [
        evidence_entry(Path(p), str(k), "explicit human evidence reference")
        for k, p in (opts.get("human_evidence") or [])
    ]
    upsert_evidence(state["human_evidence"], he_entries, by_kind=True)
    if str(opts.get("reason") or ""):
        st["reason"] = str(opts["reason"])
    if str(opts.get("warnings_note") or ""):
        state["warnings_review_note"] = str(opts["warnings_note"])
