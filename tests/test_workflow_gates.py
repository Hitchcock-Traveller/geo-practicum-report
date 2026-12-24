"""Stage gate positive and negative tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from docx import Document

from workflow_engine import advance_workflow
from workflow_fixtures import DOMAIN_CASES, DomainCase, summary_texts, write_json
from workflow_inspect import verify_state
from workflow_spec import WorkflowError, load_spec, state_path
from workflow_stages import advance_until, default_init, load_now, stage_kwargs

EXPECTED_ORDER = [
    "INTAKE_CONTRACT",
    "EVIDENCE_LEDGER",
    "TEMPLATE_BASELINE",
    "BODY_READY",
    "DENSITY_FACT_REVISION",
    "REVIEW_ADJUDICATION",
    "SUMMARY_FROZEN",
    "DOCX_AUDIT",
    "VISUAL_PAGE_VERIFY",
    "DELIVERED",
]


def _adv(
    state: dict[str, Any],
    work: Path,
    case: DomainCase,
    over: dict[str, Any] | None = None,
) -> dict[str, Any]:
    opts = stage_kwargs(state, work, case)
    opts.update(over or {})
    return advance_workflow(opts)


def test_spec_is_sole_stage_table_with_ten_stages() -> None:
    defn = load_spec()
    assert [s["id"] for s in defn["stages"]] == EXPECTED_ORDER
    assert [s["order"] for s in defn["stages"]] == list(range(1, 11))
    for stage in defn["stages"]:
        assert stage["goal"]
        assert stage["pass_conditions"]
        assert stage["source_basis"]
        assert isinstance(stage["required_inputs"], list)
        assert stage["required_inputs"]
        assert isinstance(stage["required_outputs"], list)
        assert isinstance(stage["na_condition"], str)
        assert stage["na_condition"]
        assert isinstance(stage["machine_checks"], list)
        assert stage["machine_checks"]
    modes = defn["modes"]
    assert set(modes) == {"DRAFT", "REVIEW", "FINALIZE", "MERGE"}
    for name in ("DRAFT", "REVIEW"):
        assert set(modes[name]["mandatory_stages"]) == set(EXPECTED_ORDER)
        assert modes[name]["na_allowed_stages"] == []
    fin_must = {"INTAKE_CONTRACT", "DOCX_AUDIT", "VISUAL_PAGE_VERIFY", "DELIVERED"}
    assert fin_must.issubset(set(modes["FINALIZE"]["mandatory_stages"]))
    merge_must = {"INTAKE_CONTRACT", "VISUAL_PAGE_VERIFY", "DELIVERED"}
    assert merge_must.issubset(set(modes["MERGE"]["mandatory_stages"]))


@pytest.mark.parametrize("case", DOMAIN_CASES, ids=lambda c: c.key)
def test_draft_full_walk_to_delivered_pass(case: DomainCase, tmp_path: Path) -> None:
    from workflow_fixtures import profile_for  # noqa: PLC0415

    _, ppath = profile_for(case, tmp_path / f"prof_{case.key}")
    prof = json.loads(ppath.read_text(encoding="utf-8"))
    rdir = tmp_path / f"out_{case.key}"
    work = tmp_path / f"w_{case.key}"
    default_init(rdir, work, case, {"prof": prof})
    final = advance_until(rdir, work, case)
    assert final["current_stage"] is None
    assert final["delivery_verdict"] == "PASS"
    assert final["stages"]["DELIVERED"]["status"] == "passed"
    assert verify_state(rdir) == []
    manifest = Path(
        final["stages"]["DELIVERED"]["artifacts"]["delivery_manifest"]["path"]
    )
    assert json.loads(manifest.read_text(encoding="utf-8"))["verdict"] == "PASS"


def test_stage_skip_missing_artifact_and_missing_evidence_fail(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "skip", tmp_path / "wskip"
    state = default_init(rdir, work, case)
    with pytest.raises(WorkflowError) as exc_info:
        _adv(state, work, case, {"stage": "BODY_READY"})
    assert exc_info.value.exit_code != 0
    with pytest.raises(WorkflowError):
        _adv(state, work, case, {"artifacts": []})
    rec = {
        "mode": "DRAFT",
        "domain": case.domain,
        "software": list(case.software),
        "delivery_scope": "报告",
        "rules_sources": ["模板"],
    }
    with pytest.raises(WorkflowError):
        _adv(
            state,
            work,
            case,
            {
                "artifacts": [("intake_record", write_json(work / "i.json", rec))],
                "evidence": [],
            },
        )
    assert (
        json.loads(state_path(rdir).read_text(encoding="utf-8"))["current_stage"]
        == "INTAKE_CONTRACT"
    )


def test_template_baseline_must_match_actual_template(tmp_path: Path) -> None:
    case = DOMAIN_CASES[0]
    rdir, work = tmp_path / "rb", tmp_path / "wb"
    default_init(rdir, work, case, {"prof": {"summary_paragraphs": None}})
    advance_until(rdir, work, case, "TEMPLATE_BASELINE")
    opts = stage_kwargs(load_now(rdir), work, case)
    base_path = work / "template_baseline.json"
    bad = json.loads(base_path.read_text(encoding="utf-8"))
    bad["summary_paragraphs"] = case.summary_paragraphs + 5
    write_json(base_path, bad)
    with pytest.raises(WorkflowError):
        advance_workflow(opts)


def test_body_promise_density_and_adjudication_gates(tmp_path: Path) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "rg", tmp_path / "wg"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "BODY_READY")
    body_bad = work / "body_missing_kw.md"
    body_bad.write_text("只写了读取与处理，没有给出误差指标。", encoding="utf-8")
    with pytest.raises(WorkflowError):
        _adv(load_now(rdir), work, case, {"artifacts": [("body_report", body_bad)]})

    advance_until(rdir, work, case, "DENSITY_FACT_REVISION")
    d_opts = stage_kwargs(load_now(rdir), work, case)
    dr_path = work / "density_review.json"
    dr = json.loads(dr_path.read_text(encoding="utf-8"))
    dr["unresolved_sourceless"] = ["未核实数字"]
    write_json(dr_path, dr)
    with pytest.raises(WorkflowError):
        advance_workflow(d_opts)

    advance_until(rdir, work, case, "REVIEW_ADJUDICATION")
    a_opts = stage_kwargs(load_now(rdir), work, case)
    adj_path = work / "adjudication.json"
    adj = json.loads(adj_path.read_text(encoding="utf-8"))
    adj["categories"]["style"] = [
        {"issue": "换个说法", "decision": "accept", "verified_by": "model"}
    ]
    write_json(adj_path, adj)
    with pytest.raises(WorkflowError):
        advance_workflow(a_opts)
    adj["categories"]["style"] = []
    adj["over_deleted"] = True
    write_json(adj_path, adj)
    with pytest.raises(WorkflowError):
        advance_workflow(a_opts)


def test_summary_freeze_and_render_evidence_gates(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rsum", tmp_path / "wsum"
    default_init(rdir, work, case)
    advance_until(rdir, work, case, "SUMMARY_FROZEN")
    s_opts = stage_kwargs(load_now(rdir), work, case)
    st = work / "summary_frozen.txt"
    st.write_text(
        "\n\n".join(summary_texts(case)) + "被篡改的一句额外话。\n", encoding="utf-8"
    )
    with pytest.raises(WorkflowError):
        advance_workflow(s_opts)

    rdir2, work2 = tmp_path / "rren", tmp_path / "wren"
    case2 = DOMAIN_CASES[0]
    default_init(rdir2, work2, case2)
    advance_until(rdir2, work2, case2, "VISUAL_PAGE_VERIFY")
    r_opts = stage_kwargs(load_now(rdir2), work2, case2)
    ren_path = work2 / "render_evidence.json"
    ren = json.loads(ren_path.read_text(encoding="utf-8"))
    orig_pages = list(ren["pages"])
    ren["pages"] = [p for p in orig_pages if p["role"] != "last_page"]
    write_json(ren_path, ren)
    with pytest.raises(WorkflowError):
        advance_workflow(r_opts)
    write_json(
        ren_path,
        {"renderer": "测试", "renderer_reported_pages": 4, "pages": orig_pages},
    )
    r_opts["human_evidence"] = []
    # Missing word_pagination human evidence fails static TOC gate.
    with pytest.raises(WorkflowError):
        advance_workflow(r_opts)


def test_docx_audit_summary_disappearance_blocked(tmp_path: Path) -> None:
    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "rdrop", tmp_path / "wdrop"
    rep = make_report_path(work, case)
    default_init(rdir, work, case, {"report": rep})
    advance_until(rdir, work, case, "DOCX_AUDIT")
    doc = Document(str(rep))
    last = summary_texts(case)[-1]
    for p in list(doc.paragraphs):
        if p.text.strip() == last:
            p._element.getparent().remove(p._element)
    doc.save(str(rep))
    # Either freeze drift or audit catches the disappearance; stage cannot pass.
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))
    assert load_now(rdir)["stages"]["DOCX_AUDIT"]["status"] != "passed"


def make_report_path(work: Path, case: DomainCase) -> Path:
    from workflow_fixtures import make_report  # noqa: PLC0415

    return make_report(case, work)
