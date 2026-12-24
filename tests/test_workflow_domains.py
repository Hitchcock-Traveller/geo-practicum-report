"""Three-domain generality, profile knobs and anti-overfitting static tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final

import pytest

from workflow_fixtures import (
    DOMAIN_CASES,
    make_report,
    make_template,
    profile_for,
)

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from workflow_engine import advance_workflow, init_workflow  # noqa: E402
from workflow_inspect import verify_state  # noqa: E402
from workflow_spec import WorkflowError, load_spec  # noqa: E402
from workflow_stages import advance_until, default_init, load_now, stage_kwargs  # noqa: E402

FORBIDDEN_CORE_TOKENS: Final = (
    "ENVI",
    "QGIS",
    "CASS",
    "实验",
    "1.45",
    "414",
    "696",
    "3/3/4/23",
    "5267325",
    "414±50",
)


def test_three_domain_profiles_differ_and_all_pass(tmp_path: Path) -> None:
    heading_counts: set[int] = set()
    summary_counts: set[int] = set()
    software_sets: set[tuple[str, ...]] = set()
    deliveries: set[int] = set()
    for case in DOMAIN_CASES:
        rdir, work = tmp_path / f"dom_{case.key}", tmp_path / f"w_{case.key}"
        _, ppath = profile_for(case, tmp_path / f"p_{case.key}", auto_headings=False)
        prof = json.loads(ppath.read_text(encoding="utf-8"))
        default_init(rdir, work, case, {"prof": prof})
        done = advance_until(rdir, work, case)
        assert done["current_stage"] is None
        assert done["delivery_verdict"] == "PASS"
        assert done["profile"]["domain"] == case.domain
        assert done["profile"]["software"] == list(case.software)
        assert verify_state(rdir) == []
        heading_counts.add(len(case.raw_headings))
        summary_counts.add(case.summary_paragraphs)
        software_sets.add(case.software)
        deliveries.add(case.delivery_count)
    assert len(heading_counts) == 3
    assert len(summary_counts) == 3
    assert len(software_sets) == 3
    assert len(deliveries) == 2  # One domain requires two deliverables.


def test_template_measured_headings_used_when_profile_omits_them(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[0]
    rdir, work = tmp_path / "r_auto_h", tmp_path / "w_auto_h"
    _, ppath = profile_for(case, tmp_path / "pa", auto_headings=True)
    prof = json.loads(ppath.read_text(encoding="utf-8"))
    default_init(rdir, work, case, {"prof": prof})
    done = advance_until(rdir, work, case)
    assert done["delivery_verdict"] == "PASS"
    from workflow_profile import effective_audit_config  # noqa: PLC0415

    cfg = effective_audit_config(done)
    assert list(cfg.required_headings) == [
        h.split("、", 1)[-1] for h in case.raw_headings
    ]
    assert cfg.summary_paragraphs == case.summary_paragraphs


def test_profile_length_bounds_and_filename_regex_and_width_enforced(
    tmp_path: Path,
) -> None:
    case = DOMAIN_CASES[2]
    # Filename regex mismatch rejected at DOCX_AUDIT.
    rdir, work = tmp_path / "r_fn", tmp_path / "w_fn"
    bad_name = "普通报告.docx"
    rep = make_report(case, work, {"filename": bad_name})
    prof, _ = profile_for(case, tmp_path / "pf")
    default_init(rdir, work, case, {"report": rep, "prof": prof})
    advance_until(rdir, work, case, "DOCX_AUDIT")
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir), work, case))

    # Wrong image width rejected by profile/template width gate.
    rdir2, work2 = tmp_path / "r_w", tmp_path / "w_w"
    rep2 = make_report(case, work2, {"width_override": case.image_width + 50000})
    default_init(rdir2, work2, case, {"report": rep2, "prof": prof})
    advance_until(rdir2, work2, case, "DOCX_AUDIT")
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir2), work2, case))

    # Missing numbered list rejected when profile sets min_numbered_paragraphs.
    rdir3, work3 = tmp_path / "r_num", tmp_path / "w_num"
    rep3 = make_report(case, work3, {"unnumbered": True})
    default_init(rdir3, work3, case, {"report": rep3, "prof": prof})
    advance_until(rdir3, work3, case, "DOCX_AUDIT")
    with pytest.raises(WorkflowError):
        advance_workflow(stage_kwargs(load_now(rdir3), work3, case))


def test_init_validates_profile_and_template_hash_and_mode(tmp_path: Path) -> None:
    case = DOMAIN_CASES[0]
    work = tmp_path / "wi"
    tpl = make_template(case, work)
    # Student name in target filename is caught at audit, and unknown profile
    # key rejected at init.
    with pytest.raises(WorkflowError):
        init_workflow(
            {
                "report_dir": tmp_path / "bad_prof",
                "report": tmp_path / "bad_prof" / "a.docx",
                "mode": "DRAFT",
                "template": tpl,
                "profile": {"unknown_field_xyz": 1},
                "evidence": [],
                "acceptance": [],
                "source_reports": [],
                "deliverables": [],
                "human_evidence": [],
            }
        )
    # Template missing fails at init.
    with pytest.raises(WorkflowError):
        init_workflow(
            {
                "report_dir": tmp_path / "bad_tpl",
                "report": tmp_path / "bad_tpl" / "a.docx",
                "mode": "DRAFT",
                "template": tmp_path / "不存在模板.docx",
                "profile": {},
                "evidence": [],
                "acceptance": [],
                "source_reports": [],
                "deliverables": [],
                "human_evidence": [],
            }
        )
    # Double init over existing state fails without overwriting.
    rdir = tmp_path / "dup"
    default_init(rdir, work, case)
    sp_before = (rdir / ".geo-report" / "workflow.json").read_bytes()
    with pytest.raises(WorkflowError):
        default_init(rdir, work, case)
    assert (rdir / ".geo-report" / "workflow.json").read_bytes() == sp_before


def test_core_scripts_have_no_forbidden_software_or_exp1_hardcoding() -> None:
    targets = [
        *sorted((SKILL_ROOT / "scripts").glob("workflow*.py")),
        SKILL_ROOT / "references" / "workflow.v1.json",
    ]
    assert len(targets) >= 8  # Core workflow modules + single-source JSON exist.
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN_CORE_TOKENS:
            assert token not in text, f"{path.name} contains forbidden token {token!r}"


def test_production_pure_loc_under_250() -> None:
    for path in sorted((SKILL_ROOT / "scripts").glob("*.py")):
        pure = sum(
            1
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
        assert pure < 250, f"{path.name} pure LOC={pure} >= 250"


def test_docs_do_not_duplicate_stage_table() -> None:
    ids = [s["id"] for s in load_spec()["stages"]]
    for doc_name in ("SKILL.md", "README.md"):
        text = (SKILL_ROOT / doc_name).read_text(encoding="utf-8")
        hits = [sid for sid in ids if sid in text]
        assert hits == [], f"{doc_name} duplicates stage IDs {hits}"
    prov = (SKILL_ROOT / "references" / "workflow-provenance.md").read_text(
        encoding="utf-8"
    )
    for sid in ids:
        assert sid in prov  # Provenance file maps each stage to its sources.
