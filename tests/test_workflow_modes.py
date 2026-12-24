"""Four-mode mapping, n/a, MERGE and audit warning semantics tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from docx import Document

from workflow_engine import advance_workflow
from workflow_fixtures import (
    DOMAIN_CASES,
    DomainCase,
    make_report,
    summary_texts,
    write_json,
)
from workflow_inspect import verify_state
from workflow_spec import WorkflowError, sha256_file
from workflow_stages import advance_until, default_init, load_now, stage_kwargs


def _na(rdir: Path, sid: str, reason: str, evidence: list[Path]) -> dict[str, Any]:
    return advance_workflow(
        {
            "report_dir": rdir,
            "stage": sid,
            "na": True,
            "reason": reason,
            "evidence": evidence,
        }
    )


def test_na_rules_and_finalize_skip(tmp_path: Path) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "rna_draft", tmp_path / "wna_draft"
    state = default_init(rdir, work, case, {"mode": "DRAFT"})
    ev = write_json(work / "acc.json", {"accepted": True})
    with pytest.raises(WorkflowError):
        _adv_na(state, work, case, ev)

    fin_dir, fin_work = tmp_path / "rna_fin", tmp_path / "wna_fin"
    report = make_report(case, fin_work)
    acc = write_json(fin_work / "prior_acceptance.json", {"accepted": True})
    default_init(
        fin_dir,
        fin_work,
        case,
        {
            "mode": "FINALIZE",
            "report": report,
            "acceptance": [acc],
            "prof": {},
        },
    )
    with pytest.raises(WorkflowError):
        _na(fin_dir, "INTAKE_CONTRACT", "", [acc])
    with pytest.raises(WorkflowError):
        _na(fin_dir, "INTAKE_CONTRACT", "强制阶段不可跳过", [acc])
    advance_until(fin_dir, fin_work, case, "EVIDENCE_LEDGER")
    for sid in (
        "EVIDENCE_LEDGER",
        "TEMPLATE_BASELINE",
        "BODY_READY",
        "DENSITY_FACT_REVISION",
        "REVIEW_ADJUDICATION",
        "SUMMARY_FROZEN",
    ):
        with pytest.raises(WorkflowError):
            _na(fin_dir, sid, "凭冻结与验收跳过", [])
        _na(fin_dir, sid, "凭冻结哈希与既有验收证据跳过正文", [acc])
    st = load_now(fin_dir)
    assert st["current_stage"] == "DOCX_AUDIT"
    assert st["stages"]["SUMMARY_FROZEN"]["status"] == "n_a"
    assert (
        advance_workflow(stage_kwargs(st, fin_work, case))["stages"]["DOCX_AUDIT"][
            "status"
        ]
        == "passed"
    )
    done = advance_until(fin_dir, fin_work, case)
    assert done["current_stage"] is None
    assert done["delivery_verdict"] == "PASS"
    assert verify_state(fin_dir) == []


def _adv_na(
    state: dict[str, Any], work: Path, case: DomainCase, ev: Path
) -> dict[str, Any]:
    opts = stage_kwargs(state, work, case)
    opts.update({"na": True, "reason": "已完成", "evidence": [ev]})
    return advance_workflow(opts)


def test_finalize_na_requires_acceptance_and_freeze(tmp_path: Path) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "r_noacc", tmp_path / "w_noacc"
    report = make_report(case, work)
    default_init(rdir, work, case, {"mode": "FINALIZE", "report": report})
    advance_until(rdir, work, case, "EVIDENCE_LEDGER")
    note = write_json(work / "n.json", {"ok": True})
    # State has no frozen hash (init sets frozen from report) or missing
    # acceptance -> fails.
    st = load_now(rdir)
    st_file = rdir / ".geo-report" / "workflow.json"
    raw = json.loads(st_file.read_text(encoding="utf-8"))
    raw["frozen"] = None
    st_file.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    assert st["current_stage"] == "EVIDENCE_LEDGER"
    with pytest.raises(WorkflowError):
        _na(rdir, "EVIDENCE_LEDGER", "无冻结哈希想跳过", [note])


def test_review_mode_all_stages_and_review_outputs(tmp_path: Path) -> None:
    case = DOMAIN_CASES[0]
    rdir, work = tmp_path / "r_rev", tmp_path / "w_rev"
    default_init(rdir, work, case, {"mode": "REVIEW"})
    advance_until(rdir, work, case, "BODY_READY")
    st = load_now(rdir)
    assert st["stages"]["EVIDENCE_LEDGER"]["status"] == "passed"
    assert st["stages"]["TEMPLATE_BASELINE"]["status"] == "passed"
    wrong = work / "wrong_key.md"
    wrong.write_text("读取与处理 均方根误差 空间分布", encoding="utf-8")
    opts = stage_kwargs(st, work, case)
    opts["artifacts"] = [("body_report", wrong)]
    with pytest.raises(WorkflowError):
        advance_workflow(opts)
    done = advance_until(rdir, work, case)
    assert done["stages"]["BODY_READY"]["status"] == "passed"
    assert "review_revision" in done["stages"]["BODY_READY"]["artifacts"]


def test_docx_audit_hard_error_and_warning_semantics(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "r_audit_hard", tmp_path / "w_audit_hard"
    rep = make_report(case, work)
    default_init(rdir, work, case, {"report": rep})
    advance_until(rdir, work, case, "SUMMARY_FROZEN")
    doc = Document(str(rep))
    for p in doc.paragraphs:
        if "操作记录与输出文件" in p.text:
            p.text = p.text + "参数→结果"
            break
    doc.save(str(rep))
    advance_until(rdir, work, case, "DOCX_AUDIT")
    with pytest.raises(WorkflowError) as exc_info:
        advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert exc_info.value.exit_code != 0
    assert load_now(rdir)["stages"]["DOCX_AUDIT"]["status"] != "passed"

    wcase = DOMAIN_CASES[0]
    wrdir, wwork = tmp_path / "r_warn", tmp_path / "w_warn"
    wrep = make_report(wcase, wwork)
    default_init(wrdir, wwork, wcase, {"report": wrep})
    advance_until(wrdir, wwork, wcase, "DOCX_AUDIT")
    w_opts = stage_kwargs(load_now(wrdir), wwork, wcase)
    w_opts["warnings_note"] = ""
    s8 = advance_workflow(w_opts)
    assert s8["stages"]["DOCX_AUDIT"]["status"] == "passed"
    s10 = advance_until(wrdir, wwork, wcase)
    assert s10["delivery_verdict"] == "CONDITIONAL"
    mpath = Path(s10["stages"]["DELIVERED"]["artifacts"]["delivery_manifest"]["path"])
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    assert manifest["verdict"] == "CONDITIONAL"
    assert any("警告" in item for item in manifest["unresolved_items"])


def test_merge_sources_toc_recalc_and_tamper_block(tmp_path: Path) -> None:
    c1, c2 = DOMAIN_CASES[1], DOMAIN_CASES[2]
    w1 = tmp_path / "src1_work"
    w1.mkdir(parents=True)
    src1 = make_report(c1, w1, {"filename": "第一份实训.docx"})
    default_init(w1, w1, c1, {"report": src1})
    advance_until(w1, w1, c1)
    assert load_now(w1)["delivery_verdict"] == "PASS"

    src2 = make_report(c2, tmp_path / "src2", {"filename": "第二份报告.docx"})
    merge_dir, merge_work = tmp_path / "merge_out", tmp_path / "merge_work"
    merged_docx = merge_work / "合并报告.docx"
    merged_docx.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    for case in (c1, c2):
        for raw in case.raw_headings:
            doc.add_heading(raw, level=case.level)
            if raw == case.summary_raw:
                for t in summary_texts(case):
                    doc.add_paragraph(t)
            else:
                doc.add_paragraph("合并后正文保留原报告内容并核对来源。")
    doc.save(str(merged_docx))

    unaccepted = tmp_path / "未验收.docx"
    unaccepted.write_bytes(src2.read_bytes())
    with pytest.raises(WorkflowError):
        default_init(
            tmp_path / "bad_merge",
            merge_work,
            c1,
            {
                "mode": "MERGE",
                "report": merged_docx,
                "source_reports": [src1, unaccepted],
            },
        )

    merge_items = [{"path": str(src2), "sha256": sha256_file(src2), "frozen": True}]
    merge_prof = {
        "filename_regex": None,
        "summary_heading": c1.summary_raw.split("、")[-1],
        "required_headings": ["实训任务", "成果与检验"],
        "min_numbered_paragraphs": None,
        "min_total_cjk": None,
    }
    default_init(
        merge_dir,
        merge_work,
        c1,
        {
            "mode": "MERGE",
            "report": merged_docx,
            "source_reports": [src1, src2],
            "merge_items": merge_items,
            "prof": merge_prof,
        },
    )
    ev = write_json(tmp_path / "merge_skip.json", {"reason": "子报告已单独验收"})
    advance_until(merge_dir, merge_work, c1, "EVIDENCE_LEDGER")
    for sid in (
        "EVIDENCE_LEDGER",
        "TEMPLATE_BASELINE",
        "BODY_READY",
        "DENSITY_FACT_REVISION",
        "REVIEW_ADJUDICATION",
        "SUMMARY_FROZEN",
        "DOCX_AUDIT",
    ):
        _na(merge_dir, sid, "子报告已单独验收冻结", [ev])
    with pytest.raises(WorkflowError):
        _na(merge_dir, "VISUAL_PAGE_VERIFY", "强制阶段不可跳过", [ev])
    good = stage_kwargs(load_now(merge_dir), merge_work, c1)
    good["artifacts"] = [a for a in good["artifacts"] if a[0] != "toc_recalc"]
    with pytest.raises(WorkflowError):
        advance_workflow(good)

    advance_workflow(stage_kwargs(load_now(merge_dir), merge_work, c1))
    original_src2 = src2.read_bytes()
    src2.write_bytes(original_src2 + b"tampered")
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(merge_dir), merge_work, c1))
    src2.write_bytes(original_src2)
    done = advance_until(merge_dir, merge_work, c1)
    assert done["current_stage"] is None
    assert done["delivery_verdict"] == "PASS"
    assert verify_state(merge_dir) == []
