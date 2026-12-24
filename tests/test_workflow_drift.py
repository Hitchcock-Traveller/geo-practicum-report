"""Template and frozen-text/report drift blocking and reopen tests."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

import pytest
from docx import Document

from workflow_fixtures import DOMAIN_CASES, make_report

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from workflow_engine import advance_workflow, reopen_workflow  # noqa: E402
from workflow_inspect import resume_info, status_snapshot, verify_state  # noqa: E402
from workflow_spec import WorkflowError  # noqa: E402
from workflow_stages import advance_until, default_init, load_now, stage_kwargs  # noqa: E402


def test_template_change_rolls_back_to_baseline(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rt", tmp_path / "wt"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "DENSITY_FACT_REVISION")
    tpl = Path(load_now(rdir)["template_path"])
    doc = Document(str(tpl))
    doc.paragraphs[0].text = "封面 修改后的模板抬头"
    doc.save(str(tpl))

    text, info = resume_info(rdir)
    assert info["drift_detected"] is True
    assert "漂移" in text
    assert info["receipt_chars"] <= 400

    with pytest.raises(WorkflowError) as exc_info:
        advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert exc_info.value.exit_code != 0
    rolled = load_now(rdir)
    assert rolled["current_stage"] == "TEMPLATE_BASELINE"
    assert rolled["stages"]["TEMPLATE_BASELINE"]["status"] == "pending"
    assert rolled["stages"]["DENSITY_FACT_REVISION"]["status"] == "pending"
    assert rolled["stages"]["EVIDENCE_LEDGER"]["status"] == "passed"
    done = advance_until(rdir, work, case)
    assert done["current_stage"] is None
    assert done["delivery_verdict"] == "PASS"


def test_frozen_report_and_user_text_drift_block_until_explicit_reopen(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rf", tmp_path / "wf"
    default_init(rdir, work, case)
    frozen_state = advance_until(rdir, work, case, "DOCX_AUDIT")
    assert frozen_state["stages"]["SUMMARY_FROZEN"]["status"] == "passed"
    frozen_hash = frozen_state["frozen"]["report_sha256"]

    rep = Path(frozen_state["report_path"])
    doc = Document(str(rep))
    doc.add_paragraph("冻结后偷偷追加的一句。")
    doc.save(str(rep))

    text, info = resume_info(rdir)
    assert info["drift_detected"] is True
    assert "漂移" in text
    assert status_snapshot(rdir)["drift_detected"] is True
    assert verify_state(rdir) != []
    for _ in range(2):
        with pytest.raises(WorkflowError):
            advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert load_now(rdir)["frozen"]["report_sha256"] == frozen_hash

    reopened = reopen_workflow(
        {"report_dir": rdir, "stage": "DOCX_AUDIT", "reason": "试图只重审DOCX绕过解冻"}
    )
    assert reopened["frozen"] is not None
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))

    reopened2 = reopen_workflow(
        {
            "report_dir": rdir,
            "stage": "SUMMARY_FROZEN",
            "reason": "用户要求修订总结后重新冻结",
        }
    )
    assert reopened2["frozen"] is None
    assert reopened2["current_stage"] == "SUMMARY_FROZEN"
    make_report(case, work)
    done = advance_until(rdir, work, case)
    assert done["current_stage"] is None
    assert done["delivery_verdict"] == "PASS"

    user_file = Path(done["frozen"]["user_text_path"])
    user_file.write_text(
        user_file.read_text(encoding="utf-8") + "改动", encoding="utf-8"
    )
    with pytest.raises(WorkflowError) as user_exc:
        advance_workflow({"report_dir": rdir})
    assert user_exc.value.code == "DRIFT_FROZEN"
    assert verify_state(rdir) != []
