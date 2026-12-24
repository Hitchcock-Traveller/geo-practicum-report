"""Synthetic DOCX and profile builders for workflow tests."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING, Any

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

if TYPE_CHECKING:
    from docx.document import Document as DocType

from workflow_cases import (
    DOMAIN_CASES,
    DomainCase,
    ledger_json,
    plain,
    summary_texts,
    tiny_png,
    write_json,
)

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"

__all__ = [
    "DOMAIN_CASES",
    "SCRIPTS_DIR",
    "SKILL_ROOT",
    "DomainCase",
    "ledger_json",
    "make_report",
    "make_template",
    "plain",
    "profile_for",
    "summary_texts",
    "tiny_png",
    "write_json",
]


def _add_toc_field(doc: DocType) -> None:
    instr = "TOC " + chr(92) + 'o "1-3" ' + chr(92) + "h"
    xml = (
        f"<w:p {nsdecls('w')}>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve">{instr}</w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
    )
    doc.element.body.append(parse_xml(xml))


def make_template(
    case: DomainCase, directory: Path, *, summary_n: int | None = None
) -> Path:
    """Build a synthetic teacher template DOCX with domain structure."""
    doc = Document()
    doc.add_paragraph("封面 模板单位 地理信息类报告")
    if case.toc_mode == "field":
        _add_toc_field(doc)
    else:
        for h in case.raw_headings:
            doc.add_paragraph(f"{h}\t3")
    for raw in case.raw_headings:
        doc.add_heading(raw, level=case.level)
        if plain(raw) == plain(case.summary_raw):
            for t in summary_texts(case, summary_n):
                doc.add_paragraph(t)
        else:
            doc.add_paragraph("本环节说明目标与方法要点，内容按实际过程记录组织。")
            doc.add_paragraph("操作完成后核对中间成果和参考数据的一致性并保留记录。")
            if case.min_numbered:
                doc.add_paragraph("准备输入资料", style="List Number")
                doc.add_paragraph("整理输出成果", style="List Number")
            if raw == case.raw_headings[0]:
                doc.add_paragraph().add_run().add_picture(
                    io.BytesIO(tiny_png()), width=case.image_width
                )
    path = directory / f"template_{case.key}.docx"
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path


def profile_for(
    case: DomainCase, directory: Path, *, auto_headings: bool = False
) -> tuple[dict[str, Any], Path]:
    """Build a domain-specific workflow profile and persist it as JSON."""
    prof: dict[str, Any] = {
        "domain": case.domain,
        "software": list(case.software),
        "data_types": list(case.data_types),
        "summary_min_cjk": case.summary_min,
        "summary_max_cjk": case.summary_max,
        "min_total_cjk": case.min_total,
        "banned_literals": list(case.banned),
        "check_figure_numbers": case.check_fig,
        "check_ai_references": case.check_ai,
        "student_name": case.student_name,
        "delivery_count": case.delivery_count,
        "filename_regex": case.filename_regex,
        "min_numbered_paragraphs": case.min_numbered,
        "min_figures": 1,
    }
    if not auto_headings:
        prof["summary_paragraphs"] = case.summary_paragraphs
        prof["summary_heading"] = plain(case.summary_raw)
        prof["required_headings"] = [plain(h) for h in case.raw_headings]
    return prof, write_json(directory / f"profile_{case.key}.json", prof)


def make_report(
    case: DomainCase, directory: Path, opts: dict[str, Any] | None = None
) -> Path:
    """Build an actual DOCX report matching the synthetic template."""
    cfg = opts or {}
    filename = cfg.get("filename")
    width = cfg.get("width_override") or case.image_width
    doc = Document()
    doc.add_paragraph("封面 课程名称 班级 日期")
    for raw in case.raw_headings:
        is_summary = plain(raw) == plain(case.summary_raw)
        if is_summary and not cfg.get("include_summary", True):
            continue
        doc.add_heading(raw, level=case.level)
        if is_summary:
            for t in summary_texts(case):
                doc.add_paragraph(t)
        else:
            _fill_report_section(doc, case, raw, cfg, width)
    if cfg.get("extra_heading"):
        doc.add_heading("附录补充说明", level=case.level)
        doc.add_paragraph("总结之后多出的段落，用于触发末段一致性检查。")
    path = directory / str(filename or case.filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path


def _fill_report_section(
    doc: DocType, case: DomainCase, raw: str, cfg: dict[str, Any], width: int
) -> None:
    kw = "" if cfg.get("omit_keyword") else "读取与处理、均方根误差和空间分布"
    fig = "结果如图3-1所示。" if not case.check_fig else "处理结果见下图。"
    doc.add_paragraph(f"本环节完成{kw}并核对来源。{fig}")
    doc.add_paragraph(
        "操作记录与输出文件已逐项比对，差异可追溯到原始输出，具体原因未确定。"
    )
    if case.min_numbered and not cfg.get("unnumbered") and raw == case.raw_headings[0]:
        doc.add_paragraph("第一步记录观测值", style="List Number")
        doc.add_paragraph("第二步检核闭合差", style="List Number")
    if raw == case.raw_headings[0]:
        doc.add_paragraph().add_run().add_picture(
            io.BytesIO(tiny_png((200, 60, 30))), width=width
        )
