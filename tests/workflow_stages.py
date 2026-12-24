"""Stage-driving helpers for workflow tests."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from workflow_fixtures import (
    DomainCase,
    make_report,
    make_template,
    summary_texts,
    tiny_png,
    write_json,
)
from workflow_payloads_a import TEXT_BUILDERS

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from workflow_engine import advance_workflow, init_workflow, record_workflow  # noqa: E402
from workflow_profile import effective_audit_config  # noqa: E402
from workflow_spec import load_spec  # noqa: E402
from workflow_state import load_state  # noqa: E402

__all__ = [
    "SCRIPTS_DIR",
    "SKILL_ROOT",
    "advance_until",
    "default_init",
    "load_now",
    "stage_kwargs",
    "write_json",
]


def default_init(
    report_dir: Path, work: Path, case: DomainCase, opts: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Initialize workflow state on disk for a synthetic domain case."""
    o = opts or {}
    mode = o.get("mode", "DRAFT")
    target: Path = o.get("report") or work / case.filename
    if not target.exists():
        make_report(case, work, {"filename": target.name})
    template = o.get("template")
    tpl = None if o.get("no_template") else (template or make_template(case, work))
    report_dir.mkdir(parents=True, exist_ok=True)
    prof: dict[str, Any] = dict(o["prof"]) if "prof" in o else _default_prof(case, work)
    prof.setdefault("domain", case.domain)
    prof.setdefault("software", list(case.software))
    kwargs: dict[str, Any] = {
        "report_dir": report_dir,
        "report": target,
        "mode": mode,
        "template": tpl,
        "profile": prof,
        "evidence": list(o.get("evidence", [])),
        "acceptance": list(o.get("acceptance", [])),
        "source_reports": list(o.get("source_reports", [])),
        "deliverables": list(o.get("deliverables", [])),
        "human_evidence": list(o.get("human_evidence", [])),
        "merge_items": list(o.get("merge_items", [])),
    }
    return init_workflow(kwargs)


def _default_prof(case: DomainCase, work: Path) -> dict[str, Any]:
    from workflow_fixtures import profile_for  # noqa: PLC0415

    return profile_for(case, work)[0]


def _adjudication_opts(
    state: dict[str, Any], work: Path, case: DomainCase
) -> dict[str, Any]:
    del state, case
    cats: dict[str, Any] = {
        k: [] for k in ("fact", "evidence", "coverage", "density", "style")
    }
    cats["density"] = [
        {
            "issue": "参数偏密",
            "decision": "accept",
            "evidence_ref": "模板对比",
            "verified_by": "evidence",
        }
    ]
    adj = {
        "categories": cats,
        "over_deletion_checked": True,
        "over_deleted": False,
        "coverage_intact": True,
    }
    return {
        "artifacts": [("adjudication", write_json(work / "adjudication.json", adj))]
    }


def _summary_opts(
    state: dict[str, Any], work: Path, case: DomainCase
) -> dict[str, Any]:
    n = effective_audit_config(state).summary_paragraphs
    st = work / "summary_frozen.txt"
    st.write_text("\n\n".join(summary_texts(case, n)) + "\n", encoding="utf-8")
    return {"artifacts": [("summary_text", st)]}


def _audit_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    del state, work
    note = "已人工复核：数字来自波段型号名而非结果堆砌" if case.digit_summary else ""
    return {"warnings_note": note}


def _render_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    del case
    pages = []
    for idx, role in enumerate(state["profile"]["render_roles"]):
        img = work / f"render_{role}.png"
        img.write_bytes(tiny_png((10 * (idx + 1), 80, 120)))
        pages.append(
            {
                "role": role,
                "page_number": idx + 1 if idx < 3 else 27,
                "inspected": True,
                "observed_note": f"已查看{role}页图像：标题与内容完整",
                "image_path": str(img),
            }
        )
    ren = write_json(
        work / "render_evidence.json",
        {"renderer": "测试渲染器", "renderer_reported_pages": 4, "pages": pages},
    )
    out: dict[str, Any] = {
        "artifacts": [("render_evidence", ren)],
        "human_evidence": [],
    }
    toc_mode = (
        state["profile"].get("toc_mode")
        or state["baseline"].get("toc_mode")
        or "static"
    )
    if toc_mode == "static":
        wp = work / "word_pages_human.txt"
        wp.write_text(
            "用户已在Word中核对实际页码并确认静态目录一致。\n", encoding="utf-8"
        )
        out["human_evidence"] = [("word_pagination", wp)]
    if state["mode"] == "MERGE":
        recalc = write_json(
            work / "toc_recalc.json",
            {"recalculated": True, "pages": [{"toc": "目录1", "pages": [3, 9]}]},
        )
        out["artifacts"].append(("toc_recalc", recalc))
    return out


def _deliver_opts(
    state: dict[str, Any], work: Path, case: DomainCase
) -> dict[str, Any]:
    del case
    ua = work / "user_acceptance.txt"
    ua.write_text("用户确认语气、截图与总结定稿无误，同意交付。\n", encoding="utf-8")
    if state["profile"].get("delivery_count", 1) > 1 and not state["deliverables"]:
        extra = work / "成果附图.pdf"
        extra.write_bytes(b"%PDF-1.4 synthetic map deliverable\n")
        record_workflow(
            {"report_dir": Path(state["report_dir"]), "deliverables": [extra]}
        )
    return {"human_evidence": [("user_acceptance", ua)]}


_BUILDERS: dict[str, Any] = {
    **TEXT_BUILDERS,
    "REVIEW_ADJUDICATION": _adjudication_opts,
    "SUMMARY_FROZEN": _summary_opts,
    "DOCX_AUDIT": _audit_opts,
    "VISUAL_PAGE_VERIFY": _render_opts,
    "DELIVERED": _deliver_opts,
}


def stage_kwargs(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    """Produce valid advance_workflow options for state.current_stage."""
    work.mkdir(parents=True, exist_ok=True)
    sid = state["current_stage"]
    base: dict[str, Any] = {
        "report_dir": Path(state["report_dir"]),
        "stage": sid,
        "artifacts": [],
        "evidence": [],
        "human_evidence": [],
        "reason": "阶段证据齐备，按当前模板执行",
        "na": False,
        "warnings_note": "",
    }
    base.update(_BUILDERS[sid](state, work, case))
    return base


def load_now(report_dir: Path) -> dict[str, Any]:
    """Reload workflow state from disk using current spec."""
    return load_state(report_dir, load_spec())


def advance_until(
    report_dir: Path, work: Path, case: DomainCase, stop_before: str | None = None
) -> dict[str, Any]:
    """Advance valid stages from disk until stop_before (or completion)."""
    state = load_now(report_dir)
    steps = 0
    while (
        state["current_stage"] is not None
        and state["current_stage"] != stop_before
        and steps < 20
    ):
        state = advance_workflow(stage_kwargs(state, work, case))
        steps += 1
    return state
