"""Corrupt state, restart consistency and no-template behavior tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest
from docx import Document

from workflow_fixtures import DOMAIN_CASES, summary_texts, write_json

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from audit_config import AuditConfig  # noqa: E402
from workflow_engine import advance_workflow, record_workflow  # noqa: E402
from workflow_inspect import resume_info, status_snapshot, verify_state  # noqa: E402
from workflow_spec import SPEC_PATH, WorkflowError, load_spec, state_path  # noqa: E402
from workflow_stages import advance_until, default_init, load_now, stage_kwargs  # noqa: E402


def test_corrupt_state_version_mismatch_and_missing_files_fail_closed(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rc", tmp_path / "wc"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "EVIDENCE_LEDGER")
    sp = state_path(rdir)
    good_bytes = sp.read_bytes()

    sp.write_text("{broken json", encoding="utf-8")
    calls = [
        lambda: load_now(rdir),
        lambda: verify_state(rdir),
        lambda: resume_info(rdir),
        lambda: status_snapshot(rdir),
    ]
    for fn in calls:
        with pytest.raises(WorkflowError):
            fn()

    for field, value, code in (
        ("workflow_version", "0.0.0-other", "WORKFLOW_VERSION_MISMATCH"),
        ("workflow_sha256", "f" * 64, "WORKFLOW_HASH_MISMATCH"),
        ("schema_version", 999, "WORKFLOW_VERSION_MISMATCH"),
    ):
        data = json.loads(good_bytes.decode("utf-8"))
        data[field] = value
        write_json(sp, data)
        with pytest.raises(WorkflowError) as exc_info:
            load_now(rdir)
        assert exc_info.value.code == code
        assert exc_info.value.exit_code != 0
    sp.write_bytes(good_bytes)

    intake_path = Path(
        load_now(rdir)["stages"]["INTAKE_CONTRACT"]["artifacts"]["intake_record"][
            "path"
        ]
    )
    intake_path.unlink()
    assert verify_state(rdir) != []
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))

    with pytest.raises(WorkflowError):
        resume_info(tmp_path / "missing_dir_path")


def test_hand_edited_skip_or_fake_na_caught_by_verify(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rh", tmp_path / "wh"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "BODY_READY")
    sp = state_path(rdir)
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["stages"]["EVIDENCE_LEDGER"]["status"] = "pending"
    write_json(sp, data)
    assert verify_state(rdir) != []
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))

    data["stages"]["EVIDENCE_LEDGER"]["status"] = "n_a"
    data["stages"]["EVIDENCE_LEDGER"]["reason"] = ""
    data["stages"]["EVIDENCE_LEDGER"]["evidence"] = []
    write_json(sp, data)
    assert verify_state(rdir) != []


def test_restart_resume_consistent_and_commands_never_touch_report(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rr", tmp_path / "wr"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "DENSITY_FACT_REVISION")
    rep = Path(load_now(rdir)["report_path"])
    rep_bytes, rep_mtime = rep.read_bytes(), rep.stat().st_mtime_ns
    sp = state_path(rdir)
    state_bytes = sp.read_bytes()

    text1, info1 = resume_info(rdir)
    assert info1["receipt_chars"] <= 400
    assert len(text1) <= 400
    assert status_snapshot(rdir)["current_stage"] == load_now(rdir)["current_stage"]
    assert verify_state(rdir) == []
    assert sp.read_bytes() == state_bytes

    code = (
        "import sys; from pathlib import Path; "
        f"sys.path.insert(0, {str(SKILL_ROOT / 'scripts')!r}); "
        "from workflow_inspect import resume_info; "
        "print(resume_info(Path(sys.argv[1]))[0])"
    )
    runs = [
        subprocess.run(
            [sys.executable, "-c", code, str(rdir)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=30,
        )
        for _ in range(2)
    ]
    assert runs[0].returncode == 0
    assert runs[1].returncode == 0
    assert runs[0].stdout.strip() == text1 == runs[1].stdout.strip()
    assert sp.read_bytes() == state_bytes

    note = write_json(work / "extra_ev.json", {"note": "补记"})
    record_workflow({"report_dir": rdir, "evidence": [note]})
    with pytest.raises(WorkflowError):
        advance_workflow({"report_dir": rdir, "stage": "DELIVERED"})
    assert rep.read_bytes() == rep_bytes
    assert rep.stat().st_mtime_ns == rep_mtime


def test_no_template_uses_legacy_defaults_but_never_passes(tmp_path: Path) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "no_tpl", tmp_path / "wnotpl"
    defaults = AuditConfig()
    rep = work / "无模板报告.docx"
    work.mkdir(parents=True, exist_ok=True)
    doc = Document()
    for h in defaults.required_headings:
        doc.add_heading(h, level=3)
        if h == defaults.summary_heading:
            for t in summary_texts(case, defaults.summary_paragraphs):
                doc.add_paragraph(t)
        else:
            doc.add_paragraph(
                "按默认结构完成读取与处理、均方根误差与空间分布说明并核对记录。"
            )
    doc.save(str(rep))
    prof = {
        "domain": "无模板地理实训",
        "software": ["自定义平台"],
        "min_total_cjk": None,
    }
    default_init(rdir, work, case, {"report": rep, "no_template": True, "prof": prof})
    s3 = advance_until(rdir, work, case, "BODY_READY")
    assert s3["profile"]["layout_pending_confirmation"] is True
    assert s3["stages"]["TEMPLATE_BASELINE"]["status"] == "passed"
    done = advance_until(rdir, work, case)
    assert done["delivery_verdict"] == "CONDITIONAL"
    manifest = json.loads(
        Path(
            done["stages"]["DELIVERED"]["artifacts"]["delivery_manifest"]["path"]
        ).read_text(encoding="utf-8")
    )
    assert manifest["verdict"] == "CONDITIONAL"
    assert "版式/篇幅待用户确认" in manifest["unresolved_items"]
    assert SPEC_PATH.is_file()
    assert load_spec()["schema_version"] == 1
