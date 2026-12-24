#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest>=8.3", "pydantic>=2.13", "python-docx>=1.2"]
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. Run from the skill root:
#      python -m pytest -q
# ──────────────────

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest
from docx import Document

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
from audit_config import AuditConfig, AuditInputError, AuditReport  # noqa: E402
from report_audit import audit_document  # noqa: E402

VALID_MARKDOWN: Final = """# 实验报告

## 一、实验目的

了解遥感数据处理流程。

## 二、实验内容

完成数据处理与结果分析。

## 三、实验过程与结果

读取数据并完成处理，结果已核对。

## 四、实验总结

本次实验完成了从数据到成果的整体流程，对处理环节之间的关系形成了整体认识。

通过实际操作，能够按流程完成数据处理、结果核对和成果输出，面对同类数据知道如何组织工作。

这次实验也说明，基础数据处理是后续分析的前提，形成的工作方法可以为后续课程学习和相关研究提供参考。
"""


def write_report(
    tmp_path: Path, text: str = VALID_MARKDOWN, name: str = "report.md"
) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def codes(report: AuditReport) -> set[str]:
    return {finding.code for finding in report.findings}


def test_valid_markdown_passes(tmp_path: Path) -> None:
    report = audit_document(write_report(tmp_path))
    assert report.passed


def test_missing_summary_fails(tmp_path: Path) -> None:
    path = write_report(tmp_path, VALID_MARKDOWN.split("## 四、实验总结")[0])
    report = audit_document(path)
    assert "SUMMARY_MISSING" in codes(report)
    assert not report.passed


def test_macro_elevation_is_not_rejected(tmp_path: Path) -> None:
    report = audit_document(write_report(tmp_path))
    assert report.passed
    assert "UNVERIFIED_PROSE" not in codes(report)


def test_summary_paragraph_count_is_enforced(tmp_path: Path) -> None:
    paragraphs = VALID_MARKDOWN.split("\n\n")
    path = write_report(tmp_path, "\n\n".join(paragraphs[:-1]))
    report = audit_document(path)
    assert "SUMMARY_PARAGRAPHS" in codes(report)


def test_heading_spacing_defect_is_caught(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对。\n\n## 四", "结果已核对。\n## 四")
    report = audit_document(write_report(tmp_path, text))
    assert "HEADING_SPACING" in codes(report)


@pytest.mark.parametrize("symbol", ["→", "「", "—"])
def test_banned_symbols_fail(tmp_path: Path, symbol: str) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", f"结果已核对{symbol}")
    report = audit_document(write_report(tmp_path, text))
    assert "BANNED_LITERAL" in codes(report)


def test_figure_number_fails(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", "结果如图3-1所示")
    report = audit_document(write_report(tmp_path, text))
    assert "FIGURE_NUMBER" in codes(report)


def test_ai_reference_fails(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", "使用AI助手核对结果")
    report = audit_document(write_report(tmp_path, text))
    assert "AI_REFERENCE" in codes(report)


def test_verified_unknown_is_not_automatically_rejected(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", "差异可追溯到校正输出，具体原因未确定")
    report = audit_document(write_report(tmp_path, text))
    assert report.passed


def test_summary_digits_warn_without_failing(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("整体认识", "整体认识，验证R²为0.90")
    report = audit_document(write_report(tmp_path, text))
    assert report.passed
    assert "SUMMARY_DIGITS_REVIEW" in codes(report)


def test_summary_length_limits_are_configurable(tmp_path: Path) -> None:
    config = AuditConfig(summary_min_cjk=200, summary_max_cjk=220)
    report = audit_document(write_report(tmp_path), config)
    assert "SUMMARY_LENGTH" in codes(report)


def test_student_name_in_filename_is_rejected(tmp_path: Path) -> None:
    path = write_report(tmp_path, name="report_张三.md")
    report = audit_document(path, AuditConfig(student_name="张三"))
    assert "STUDENT_NAME_IN_FILENAME" in codes(report)


def test_valid_docx_passes(tmp_path: Path) -> None:
    path = tmp_path / "report.docx"
    doc = Document()
    for heading in (
        "一、实验目的",
        "二、实验内容",
        "三、实验过程与结果",
        "四、实验总结",
    ):
        doc.add_heading(heading, level=3)
        if heading != "四、实验总结":
            doc.add_paragraph("完成对应内容并核对结果。")
    doc.add_paragraph("本次实验完成了整体流程，形成了对处理环节的整体认识。")
    doc.add_paragraph("通过实际操作，能够按流程完成数据处理、结果核对和成果输出。")
    doc.add_paragraph("形成的工作方法可以为后续课程学习和相关研究提供参考。")
    doc.save(str(path))
    report = audit_document(path)
    assert report.passed


def test_docx_missing_summary_fails(tmp_path: Path) -> None:
    path = tmp_path / "report.docx"
    doc = Document()
    doc.add_heading("一、实验目的", level=3)
    doc.add_paragraph("了解处理流程。")
    doc.save(str(path))
    report = audit_document(path)
    assert "SUMMARY_MISSING" in codes(report)


def test_figure_number_check_can_be_disabled(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", "结果如图3-1所示")
    report = audit_document(
        write_report(tmp_path, text),
        AuditConfig(check_figure_numbers=False),
    )
    assert report.passed


def test_ai_check_can_be_disabled(tmp_path: Path) -> None:
    text = VALID_MARKDOWN.replace("结果已核对", "使用AI助手核对结果")
    report = audit_document(
        write_report(tmp_path, text),
        AuditConfig(check_ai_references=False),
    )
    assert report.passed


def test_markdown_works_when_docx_import_is_unavailable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = write_report(tmp_path)
    monkeypatch.setitem(sys.modules, "docx", None)
    import report_audit as audit_module  # noqa: PLC0415  # Reload after blocking docx.

    reloaded = importlib.reload(audit_module)
    report = reloaded.audit_document(path)
    assert report.passed


def test_docx_dependency_failure_is_a_typed_input_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "report.docx"
    Document().save(str(path))
    monkeypatch.setitem(sys.modules, "docx", None)
    with pytest.raises(AuditInputError, match="docx"):
        audit_document(path)


def test_invalid_docx_is_a_typed_input_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.docx"
    path.write_text("not an Office Open XML package", encoding="utf-8")
    with pytest.raises(AuditInputError, match=r"docx|DOCX"):
        audit_document(path)


def test_cli_help_exits_zero() -> None:
    script = SKILL_ROOT / "scripts" / "report_cli.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0


def test_cli_returns_zero_for_valid_and_one_for_invalid(tmp_path: Path) -> None:
    valid = write_report(tmp_path)
    invalid = write_report(
        tmp_path, VALID_MARKDOWN.split("## 四、实验总结")[0], "invalid.md"
    )
    script = SKILL_ROOT / "scripts" / "report_cli.py"
    good = subprocess.run(
        [sys.executable, str(script), str(valid)],
        capture_output=True,
        timeout=20,
        check=False,
    )
    bad = subprocess.run(
        [sys.executable, str(script), str(invalid)],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert good.returncode == 0
    assert bad.returncode == 1
