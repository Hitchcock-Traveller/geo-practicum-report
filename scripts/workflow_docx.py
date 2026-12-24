"""Template measurement and document text extraction helpers."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any
from zipfile import BadZipFile

from audit_config import AuditConfig
from workflow_spec import fail, norm_heading

if TYPE_CHECKING:
    from pathlib import Path

    from docx.document import Document as DocumentClass
    from docx.text.paragraph import Paragraph


def load_docx(path: Path) -> DocumentClass:
    """Open a DOCX file or fail with a typed WorkflowError."""
    from docx import Document  # noqa: PLC0415
    from docx.opc.exceptions import PackageNotFoundError  # noqa: PLC0415

    if not path.is_file():
        fail("DOCX_MISSING", f"DOCX file not found: {path}", 2)
    try:
        return Document(str(path))
    except (PackageNotFoundError, BadZipFile, OSError, ValueError) as exc:
        fail("DOCX_INVALID", f"cannot open DOCX {path}: {exc}", 2)


def _is_heading_style(p: Paragraph) -> bool:
    return p.style is not None and str(p.style.name or "").startswith("Heading")


def _section_paragraphs(doc: DocumentClass, summary_heading: str) -> list[str]:
    out: list[str] = []
    inside = False
    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        if _is_heading_style(p):
            if inside:
                break
            if norm_heading(text) == norm_heading(summary_heading):
                inside = True
            continue
        if inside and not text.startswith(("[[", "![")):
            out.append(text)
    return out


def _pick_summary_heading(raw_headings: list[str], profile: dict[str, Any]) -> str:
    explicit = profile.get("summary_heading")
    if isinstance(explicit, str) and explicit.strip():
        return norm_heading(explicit)
    for raw in reversed(raw_headings):
        if any(m in raw for m in ("总结", "小结", "心得")):
            return norm_heading(raw)
    if raw_headings:
        return norm_heading(raw_headings[-1])
    return norm_heading(AuditConfig().summary_heading)


def count_numbered(doc: DocumentClass) -> int:
    """Count non-heading paragraphs with direct or style-inherited numbering."""
    from docx.oxml.ns import qn  # noqa: PLC0415

    style_root = doc.styles.element
    numbered = {
        s.get(qn("w:styleId")) for s in style_root.xpath("./w:style[.//w:numPr]")
    }
    heading_ids = {
        s.get(qn("w:styleId"))
        for s in style_root.xpath("./w:style")
        if str(s.get(qn("w:styleId")) or "").startswith("Heading")
    }
    count = 0
    for pel in doc.element.body:
        if pel.tag != qn("w:p"):
            continue
        ps = pel.xpath("./w:pPr/w:pStyle")
        sid = ps[0].get(qn("w:val")) if ps else None
        if sid in heading_ids:
            continue
        if pel.xpath("./w:pPr/w:numPr") or (sid and sid in numbered):
            count += 1
    return count


def _body_font_sizes(doc: DocumentClass) -> list[float]:
    sizes: set[float] = set()
    for p in doc.paragraphs:
        if _is_heading_style(p) or not p.text.strip():
            continue
        sizes.update(
            round(r.font.size.pt, 2) for r in p.runs if r.font.size is not None
        )
    return sorted(sizes)


def _no_template_baseline(prof: dict[str, Any]) -> dict[str, Any]:
    base = AuditConfig()
    headings = prof.get("required_headings") or list(base.required_headings)
    sh = prof.get("summary_heading") or base.summary_heading
    return {
        "headings": [norm_heading(str(h)) for h in headings],
        "summary_heading": norm_heading(str(sh)),
        "summary_paragraphs": int(
            prof.get("summary_paragraphs") or base.summary_paragraphs
        ),
        "heading_styles": {},
        "image_widths_emu": [],
        "has_toc_field": False,
        "body_font_sizes_pt": [],
        "numbered_paragraphs": 0,
        "toc_mode": prof.get("toc_mode") or "static",
    }


def measure_template(
    path: Path | None, profile: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Measure headings, summary section, styles, widths and TOC mode."""
    prof = profile or {}
    if path is None:
        return _no_template_baseline(prof)
    doc = load_docx(path)
    raw_h = [
        p.text.strip()
        for p in doc.paragraphs
        if _is_heading_style(p) and p.text.strip()
    ]
    sh = _pick_summary_heading(raw_h, prof)
    styles = {
        norm_heading(p.text): (str(p.style.name) if p.style is not None else "")
        for p in doc.paragraphs
        if _is_heading_style(p) and p.text.strip()
    }
    has_toc = bool(re.search(r"<w:instrText[^>]*>[^<]*TOC", doc.element.xml))
    return {
        "headings": list(dict.fromkeys(norm_heading(h) for h in raw_h)),
        "summary_heading": sh,
        "summary_paragraphs": len(_section_paragraphs(doc, sh)),
        "heading_styles": styles,
        "image_widths_emu": sorted(
            {int(s.width) for s in doc.inline_shapes if s.width}
        ),
        "has_toc_field": has_toc,
        "body_font_sizes_pt": _body_font_sizes(doc),
        "numbered_paragraphs": count_numbered(doc),
        "toc_mode": prof.get("toc_mode") or ("field" if has_toc else "static"),
    }


def read_paragraphs(path: Path) -> list[tuple[str, bool]]:
    """Return non-empty (text, is_heading) blocks matching report_audit rules."""
    if path.suffix.lower() == ".docx":
        return [
            (p.text.strip(), _is_heading_style(p))
            for p in load_docx(path).paragraphs
            if p.text.strip()
        ]
    blocks: list[tuple[str, bool]] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            blocks.append(("\n".join(buf), False))
            buf.clear()

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,6}\s+", stripped):
            flush()
            blocks.append((stripped, True))
        elif not stripped:
            flush()
        else:
            buf.append(stripped)
    flush()
    return blocks


def read_full_text(path: Path) -> str:
    """Read full text of a Markdown/text/DOCX report."""
    if path.suffix.lower() == ".docx":
        doc = load_docx(path)
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        parts.extend(
            cell.text.strip()
            for t in doc.tables
            for row in t.rows
            for cell in row.cells
            if cell.text.strip()
        )
        return "\n".join(parts)
    return path.read_text(encoding="utf-8")


def extract_summary_blocks(path: Path, summary_heading: str) -> list[str]:
    """Extract summary paragraph texts from report using summary_heading."""
    out: list[str] = []
    inside = False
    for text, is_h in read_paragraphs(path):
        if is_h:
            if inside:
                break
            if norm_heading(text) == norm_heading(summary_heading):
                inside = True
            continue
        if inside and not text.startswith(("[[", "![")):
            out.append(text)
    return out
