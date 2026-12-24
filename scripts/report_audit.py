"""Read, audit and report Markdown, plain-text and DOCX practicum reports."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, assert_never
from zipfile import BadZipFile

from audit_config import (
    AuditConfig,
    AuditInputError,
    AuditReport,
    Finding,
    ReportMetrics,
)

if TYPE_CHECKING:
    from pathlib import Path

AI_PATTERN: Final = re.compile(r"(?<![A-Za-z])AI(?![A-Za-z])|助手|脚本辅助|对话(?!框)")
FIGURE_PATTERN: Final = re.compile(r"图\s*\d+(?:\s*[-–—]\s*\d+)?")
CJK_PATTERN: Final = re.compile(r"[\u4e00-\u9fff]")


@dataclass(frozen=True, slots=True)
class _Block:
    text: str
    heading: bool
    spacing_ok: bool = True


@dataclass(frozen=True, slots=True)
class _DocumentData:
    blocks: tuple[_Block, ...]
    full_text: str
    figures: int


@dataclass(frozen=True, slots=True)
class _SummaryAudit:
    findings: tuple[Finding, ...]
    text: str
    paragraph_count: int


class _DocumentKind(StrEnum):
    MARKDOWN = "markdown"
    DOCX = "docx"


def _cjk_count(text: str) -> int:
    return len(CJK_PATTERN.findall(text))


def _normalize_heading(text: str) -> str:
    plain = re.sub(r"^#{1,6}\s*", "", text.strip())
    return re.sub(r"^[一二三四五六七八九十]+、\s*", "", plain).strip()


def _document_kind(path: Path) -> _DocumentKind:
    kinds = {
        ".md": _DocumentKind.MARKDOWN,
        ".txt": _DocumentKind.MARKDOWN,
        ".docx": _DocumentKind.DOCX,
    }
    kind = kinds.get(path.suffix.lower())
    if kind is None:
        raise AuditInputError(path, "only .md, .txt and .docx are supported")
    return kind


def _markdown_data(path: Path) -> _DocumentData:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    blocks: list[_Block] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            blocks.append(_Block("\n".join(buffer), heading=False))
            buffer.clear()

    for index, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^#{1,6}\s+", stripped):
            flush()
            needs_blank = stripped.startswith("## ") and not stripped.startswith("### ")
            previous_blank = index == 0 or not lines[index - 1].strip()
            next_blank = index + 1 == len(lines) or not lines[index + 1].strip()
            spacing_ok = not needs_blank or (previous_blank and next_blank)
            blocks.append(_Block(stripped, heading=True, spacing_ok=spacing_ok))
        elif not stripped:
            flush()
        else:
            buffer.append(stripped)
    flush()
    figures = len(
        re.findall(r"^\[\[[^\]]+\]\]$|^!\[[^\]]*\]\([^)]+\)$", text, re.MULTILINE)
    )
    return _DocumentData(tuple(blocks), text, figures)


def _docx_data(path: Path) -> _DocumentData:
    from docx import Document  # noqa: PLC0415  # Lazy optional DOCX dependency.
    from docx.opc.exceptions import PackageNotFoundError  # noqa: PLC0415

    try:
        doc = Document(str(path))
    except (PackageNotFoundError, BadZipFile) as exc:
        raise AuditInputError(path, f"invalid DOCX package: {exc}") from exc
    blocks = tuple(
        _Block(
            p.text.strip(),
            heading=p.style is not None and (p.style.name or "").startswith("Heading"),
        )
        for p in doc.paragraphs
        if p.text.strip()
    )
    table_text = "\n".join(
        cell.text for table in doc.tables for row in table.rows for cell in row.cells
    )
    full_text = "\n".join(block.text for block in blocks) + "\n" + table_text
    return _DocumentData(blocks, full_text, len(doc.inline_shapes))


def _read_document(path: Path) -> _DocumentData:
    kind = _document_kind(path)
    try:
        match kind:
            case _DocumentKind.MARKDOWN:
                return _markdown_data(path)
            case _DocumentKind.DOCX:
                return _docx_data(path)
            case _ as unreachable:
                assert_never(unreachable)
    except (OSError, UnicodeError, ImportError) as exc:
        raise AuditInputError(path, str(exc)) from exc


def _section_body(data: _DocumentData, heading: str) -> tuple[_Block, ...] | None:
    for index, block in enumerate(data.blocks):
        if _normalize_heading(block.text) != heading:
            continue
        body: list[_Block] = []
        for candidate in data.blocks[index + 1 :]:
            if candidate.heading:
                break
            if candidate.text.startswith("[[") or candidate.text.startswith("!["):
                continue
            body.append(candidate)
        return tuple(body)
    return None


def _structure_findings(data: _DocumentData, rules: AuditConfig) -> list[Finding]:
    normalized = {_normalize_heading(block.text) for block in data.blocks}
    findings = [
        Finding("HEADING_MISSING", f"missing heading: {heading}")
        for heading in rules.required_headings
        if heading != rules.summary_heading and heading not in normalized
    ]
    if rules.require_blank_around_headings:
        findings.extend(
            Finding("HEADING_SPACING", f"blank line required around: {block.text}")
            for block in data.blocks
            if block.heading and not block.spacing_ok
        )
    return findings


def _summary_audit(data: _DocumentData, rules: AuditConfig) -> _SummaryAudit:
    summary = _section_body(data, rules.summary_heading)
    if summary is None:
        finding = Finding(
            "SUMMARY_MISSING", f"missing section: {rules.summary_heading}"
        )
        return _SummaryAudit((finding,), "", 0)
    text = "\n".join(block.text for block in summary)
    findings: list[Finding] = []
    if len(summary) != rules.summary_paragraphs:
        findings.append(
            Finding(
                "SUMMARY_PARAGRAPHS",
                f"expected {rules.summary_paragraphs}, got {len(summary)}",
            )
        )
    summary_cjk = _cjk_count(text)
    too_short = (
        rules.summary_min_cjk is not None and summary_cjk < rules.summary_min_cjk
    )
    too_long = rules.summary_max_cjk is not None and summary_cjk > rules.summary_max_cjk
    if too_short or too_long:
        findings.append(
            Finding("SUMMARY_LENGTH", f"summary has {summary_cjk} CJK characters")
        )
    if summary and not summary[-1].text.endswith(("。", "！", "？", "!", "?")):
        findings.append(
            Finding("SUMMARY_INCOMPLETE", "summary lacks terminal punctuation")
        )
    if re.search(r"\d", text):
        findings.append(
            Finding(
                "SUMMARY_DIGITS_REVIEW",
                "review whether these are result numbers",
                warning=True,
            )
        )
    return _SummaryAudit(tuple(findings), text, len(summary))


def _text_findings(
    path: Path, data: _DocumentData, rules: AuditConfig
) -> list[Finding]:
    findings = [
        Finding("BANNED_LITERAL", f"found banned literal: {literal}")
        for literal in rules.banned_literals
        if literal in data.full_text
    ]
    figure_match = (
        FIGURE_PATTERN.search(data.full_text) if rules.check_figure_numbers else None
    )
    if figure_match:
        findings.append(
            Finding("FIGURE_NUMBER", f"found figure number: {figure_match.group()}")
        )
    if rules.check_ai_references and AI_PATTERN.search(data.full_text):
        findings.append(Finding("AI_REFERENCE", "AI-related wording found"))
    if rules.student_name and rules.student_name in path.name:
        findings.append(Finding("STUDENT_NAME_IN_FILENAME", path.name))
    return findings


def audit_document(path: Path, config: AuditConfig | None = None) -> AuditReport:
    """Audit one report and return findings plus measured section values."""
    rules = config or AuditConfig()
    data = _read_document(path)
    summary = _summary_audit(data, rules)
    findings = [
        *_structure_findings(data, rules),
        *summary.findings,
        *_text_findings(path, data, rules),
    ]
    metrics = ReportMetrics(
        _cjk_count(data.full_text),
        _cjk_count(summary.text),
        summary.paragraph_count,
        data.figures,
    )
    return AuditReport(tuple(findings), metrics)
