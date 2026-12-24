"""Regression tests for F1-F4 from cross-family independent review."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

from test_workflow_cli import run_cli
from workflow_fixtures import DOMAIN_CASES, write_json

if TYPE_CHECKING:
    from collections.abc import Callable

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from workflow_engine import advance_workflow  # noqa: E402
from workflow_inspect import resume_info, verify_state  # noqa: E402
from workflow_spec import WorkflowError, state_path  # noqa: E402
from workflow_stages import (  # noqa: E402
    advance_until,
    default_init,
    load_now,
    stage_kwargs,
)


def _tamper_json(path: Path, mutator: Callable[[dict[str, Any]], None]) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    mutator(data)
    write_json(path, data)


def test_f1a_tampered_closed_ledger_cannot_pass_body_or_verify(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[0]
    rdir, work = tmp_path / "rf1a", tmp_path / "wf1a"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "BODY_READY")
    lpath = Path(
        load_now(rdir)["stages"]["EVIDENCE_LEDGER"]["artifacts"]["evidence_ledger"][
            "path"
        ]
    )
    _tamper_json(
        lpath,
        lambda d: d.update({"promises": [], "items": [{"id": "x"}]}),
    )
    assert verify_state(rdir) != []
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert load_now(rdir)["current_stage"] == "BODY_READY"


def test_f1b_tampered_audit_result_blocks_delivery_and_verify(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "rf1b", tmp_path / "wf1b"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "DELIVERED")
    sp = state_path(rdir)
    good_sp = sp.read_bytes()
    apath = Path(
        load_now(rdir)["stages"]["DOCX_AUDIT"]["artifacts"]["audit_result"]["path"]
    )
    _tamper_json(
        apath,
        lambda d: d.update({"warnings": [], "exit_code": 0, "errors": []}),
    )
    assert verify_state(rdir) != []
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert load_now(rdir)["stages"]["DELIVERED"]["status"] != "passed"
    assert sp.read_bytes() != good_sp

    # Forged state updating sha256 still blocked by extra_errors / report hash.
    from workflow_deliver import compute_delivery_assessment  # noqa: PLC0415
    from workflow_spec import load_spec, sha256_file  # noqa: PLC0415

    _tamper_json(
        apath,
        lambda d: d.update({"extra_errors": ["BOGUS_HARD"], "report_sha256": "f" * 64}),
    )
    forged = load_now(rdir)
    forged["stages"]["DOCX_AUDIT"]["artifacts"]["audit_result"]["sha256"] = sha256_file(
        apath
    )
    write_json(sp, forged)
    blockers, _ = compute_delivery_assessment(load_now(rdir), load_spec())
    assert blockers
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))


def test_f1c_hand_marked_passed_with_wrong_hash_rejected(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rf1c", tmp_path / "wf1c"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "EVIDENCE_LEDGER")
    decoy = work / "decoy.json"
    decoy.write_text('{"fake": true}\n', encoding="utf-8")
    sp = state_path(rdir)
    data = json.loads(sp.read_text(encoding="utf-8"))
    s2 = data["stages"]["EVIDENCE_LEDGER"]
    s2["status"] = "passed"
    s2["completed_at"] = "2026-12-24T00:00:00+00:00"
    s2["artifacts"]["evidence_ledger"] = {
        "path": str(decoy.resolve()),
        "sha256": "0" * 64,
    }
    write_json(sp, data)
    assert verify_state(rdir) != []
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))


def test_f1d_fulfillment_cannot_drop_or_rewrite_stage2_promises(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[0]
    rdir, work = tmp_path / "rf1d", tmp_path / "wf1d"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "BODY_READY")
    opts = stage_kwargs(load_now(rdir), work, case)
    fpath = Path(dict(opts["artifacts"])["ledger_fulfillment"])
    _tamper_json(fpath, lambda d: d.update({"promises": []}))
    with pytest.raises(WorkflowError) as e1:
        advance_workflow(opts)
    assert e1.value.code == "LEDGER_PROMISES_EMPTY"

    # Rewritten promise text must also fail.
    base_lp = Path(
        load_now(rdir)["stages"]["EVIDENCE_LEDGER"]["artifacts"]["evidence_ledger"][
            "path"
        ]
    )
    base_data = json.loads(base_lp.read_text(encoding="utf-8"))
    base_data["promises"][0]["text"] = "改写后的简化承诺"
    for p in base_data["promises"]:
        p["status"] = "fulfilled"
        p["report_location"] = "第1节"
    write_json(fpath, base_data)
    with pytest.raises(WorkflowError) as e2:
        advance_workflow(opts)
    assert e2.value.code == "PROMISE_SET_MISMATCH"
    assert verify_state(rdir) == []


def test_f2_render_entry_missing_role_gives_controlled_error_no_traceback(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rf2", tmp_path / "wf2"
    default_init(rdir, work, case)
    state = advance_until(rdir, work, case, "VISUAL_PAGE_VERIFY")
    opts = stage_kwargs(state, work, case)
    ren_path = Path(dict(opts["artifacts"])["render_evidence"])
    _tamper_json(
        ren_path,
        lambda d: d["pages"].append(
            {
                "page_number": 99,
                "inspected": True,
                "observed_note": "extra entry without role",
                "image_path": d["pages"][0]["image_path"],
            }
        ),
    )
    with pytest.raises(WorkflowError) as exc_info:
        advance_workflow(opts)
    assert exc_info.value.code == "RENDER_PAGE_INVALID"

    # Also verify clean subprocess CLI behavior after fresh state.
    rdir2, work2 = tmp_path / "rf2cli", tmp_path / "wf2cli"
    default_init(rdir2, work2, case)
    advance_until(rdir2, work2, case, "VISUAL_PAGE_VERIFY")
    st2 = load_now(rdir2)
    o2 = stage_kwargs(st2, work2, case)
    rp2 = Path(dict(o2["artifacts"])["render_evidence"])
    _tamper_json(
        rp2,
        lambda d: d["pages"].append(
            {
                "page_number": 99,
                "inspected": True,
                "observed_note": "no role",
                "image_path": d["pages"][0]["image_path"],
            }
        ),
    )
    args = ["advance", "--report-dir", str(rdir2)]
    for k, p in o2["artifacts"]:
        args += ["--artifact", f"{k}={p}"]
    for k, p in o2["human_evidence"]:
        args += ["--human-evidence", f"{k}={p}"]
    res = run_cli(*args)
    assert res.returncode != 0
    assert "Traceback" not in res.stderr


def test_f3_user_wording_dead_flag_removed() -> None:
    help_res = run_cli("advance", "--help")
    assert help_res.returncode == 0
    assert "--user-wording" not in help_res.stdout
    bad = run_cli("advance", "--report-dir", "X", "--user-wording")
    assert bad.returncode == 2
    assert "Traceback" not in bad.stderr


def test_f4_resume_merge_source_drift_next_action_not_reopen(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[0]
    work = tmp_path / "wmerge"
    default_init(work / "s1", work / "b1", case)
    s1 = advance_until(work / "s1", work / "b1", case)
    default_init(work / "s2", work / "b2", case)
    s2 = advance_until(work / "s2", work / "b2", case)
    src1 = Path(s1["report_path"])
    src2 = Path(s2["report_path"])
    mdir = tmp_path / "mrun"
    prof = {
        "domain": case.domain,
        "merge_items": [
            {
                "path": str(src1),
                "sha256": s1["frozen"]["report_sha256"],
                "accepted": True,
            },
            {
                "path": str(src2),
                "sha256": s2["frozen"]["report_sha256"],
                "accepted": True,
            },
        ],
    }
    default_init(
        mdir,
        work / "bm",
        case,
        {"mode": "MERGE", "source_reports": [src1, src2], "prof": prof},
    )
    original_bytes = src1.read_bytes()
    src1.write_bytes(original_bytes + b"\nchanged-source\n")
    try:
        receipt, info = resume_info(mdir)
        assert info["drift_detected"] is True
        assert "reopen" not in info["next_action"].lower()
        assert "源" in info["next_action"] or "init" in info["next_action"]
        assert len(receipt) <= 400
        assert verify_state(mdir) != []
    finally:
        src1.write_bytes(original_bytes)
