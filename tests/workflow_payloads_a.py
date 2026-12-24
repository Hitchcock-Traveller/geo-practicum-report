"""Fixture payloads for stages 1-5."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from workflow_fixtures import DomainCase, ledger_json, write_json

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from workflow_profile import measure_template  # noqa: E402


def intake_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    """Payload for INTAKE_CONTRACT."""
    del case
    rec = {
        "mode": state["mode"],
        "domain": state["profile"]["domain"],
        "software": state["profile"]["software"],
        "delivery_scope": "报告DOCX成品及验证记录",
        "rules_sources": ["当前教师模板", "用户最新规矩说明"],
    }
    note = work / "rules_note.txt"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "用户最新规矩：模板优先、事实可查、总结冻结后不改。", encoding="utf-8"
    )
    return {
        "artifacts": [("intake_record", write_json(work / "intake_record.json", rec))],
        "evidence": [note],
    }


def ledger_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    """Payload for EVIDENCE_LEDGER."""
    del state
    src = work / "source_facts.txt"
    src.write_text("原始结果文件实测值与处理记录。", encoding="utf-8")
    led = ledger_json(case, fulfilled=False)
    return {
        "artifacts": [
            ("evidence_ledger", write_json(work / "evidence_ledger.json", led))
        ],
        "evidence": [src],
    }


def baseline_opts(
    state: dict[str, Any], work: Path, case: DomainCase
) -> dict[str, Any]:
    """Payload for TEMPLATE_BASELINE."""
    m = measure_template(
        Path(state["template_path"]) if state["template_path"] else None,
        state["profile"],
    )
    base = {
        "template_sha256": state["template_sha256"],
        "no_template": state["template_path"] is None,
        "headings": m["headings"],
        "summary_heading": m["summary_heading"],
        "summary_paragraphs": m["summary_paragraphs"],
        "toc_mode": case.toc_mode if state["template_path"] else m["toc_mode"],
        "layout": {"note": "实测模板字体/样式/图宽/编号", "level": case.level},
    }
    return {
        "artifacts": [
            ("template_baseline", write_json(work / "template_baseline.json", base))
        ]
    }


def body_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    """Payload for BODY_READY (updates ledger promises to fulfilled on disk)."""
    body = work / (
        "review_revision.md" if state["mode"] == "REVIEW" else "body_draft.md"
    )
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text(
        "读取与处理、均方根误差和空间分布均已在正文给出并核对来源。\n\n各环节按顺序衔接。",
        encoding="utf-8",
    )
    fulfill = write_json(
        work / "ledger_fulfillment.json", ledger_json(case, fulfilled=True)
    )
    if state["mode"] == "REVIEW":
        notes = write_json(
            work / "revision_notes.json",
            {"verified_changes": ["保留原结构，修正核实指标"]},
        )
        return {
            "artifacts": [
                ("review_revision", body),
                ("revision_notes", notes),
                ("ledger_fulfillment", fulfill),
            ]
        }
    return {"artifacts": [("body_report", body), ("ledger_fulfillment", fulfill)]}


def density_opts(state: dict[str, Any], work: Path, case: DomainCase) -> dict[str, Any]:
    """Payload for DENSITY_FACT_REVISION."""
    del state, case
    revised = work / "revised_body.md"
    filler = (
        "依据目标保留影响方法理解的异常说明与关键检验指标，删去截图已展示的重复参数和无效流水记录。"
        * 5
    )
    revised.write_text("读取与处理、均方根误差和空间分布。" + filler, encoding="utf-8")
    review = {
        "reviewed": True,
        "fabricated_success": False,
        "removed_sourceless": ["删除无出处耗时数字"],
        "removed_rework_or_screenshot_redundancy": ["收回截图已展示的参数"],
        "retained_method_anomalies": [
            {"note": "保留存储顺序异常说明", "source": "过程记录"}
        ],
        "unresolved_sourceless": [],
    }
    return {
        "artifacts": [
            ("revised_body", revised),
            ("density_review", write_json(work / "density_review.json", review)),
        ]
    }


TEXT_BUILDERS = {
    "INTAKE_CONTRACT": intake_opts,
    "EVIDENCE_LEDGER": ledger_opts,
    "TEMPLATE_BASELINE": baseline_opts,
    "BODY_READY": body_opts,
    "DENSITY_FACT_REVISION": density_opts,
}
