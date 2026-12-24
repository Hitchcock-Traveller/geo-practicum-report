"""Domain case definitions and small pure helpers for workflow tests."""

from __future__ import annotations

import json
import re
import struct
import zlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class DomainCase:
    """One synthetic domain template and profile specification."""

    key: str
    domain: str
    software: tuple[str, ...]
    data_types: tuple[str, ...]
    raw_headings: tuple[str, ...]
    summary_raw: str
    summary_paragraphs: int
    summary_min: int
    summary_max: int
    min_total: int
    banned: tuple[str, ...]
    check_fig: bool
    check_ai: bool
    student_name: str
    filename: str
    level: int
    toc_mode: str
    delivery_count: int
    filename_regex: str | None
    image_width: int
    min_numbered: int | None
    digit_summary: bool = False


DOMAIN_CASES: Final = (
    DomainCase(
        key="rs",
        domain="遥感影像定量反演",
        software=("RSBench",),
        data_types=("多光谱栅格",),
        raw_headings=(
            "一、研究目标",
            "二、处理内容",
            "三、处理过程与结果",
            "四、精度验证",
            "五、总结与体会",
        ),
        summary_raw="五、总结与体会",
        summary_paragraphs=2,
        summary_min=70,
        summary_max=280,
        min_total=120,
        banned=("→", "「", "」"),
        check_fig=False,
        check_ai=True,
        student_name="张三甲",
        filename="水体反演报告.docx",
        level=2,
        toc_mode="static",
        delivery_count=1,
        filename_regex=None,
        image_width=1100000,
        min_numbered=None,
        digit_summary=True,
    ),
    DomainCase(
        key="gis",
        domain="GIS空间分析地理实训",
        software=("GeoKit Desktop",),
        data_types=("矢量路网", "兴趣点"),
        raw_headings=("实训任务", "空间分析过程", "成果与检验", "实训心得"),
        summary_raw="实训心得",
        summary_paragraphs=4,
        summary_min=60,
        summary_max=320,
        min_total=130,
        banned=("->", "—"),
        check_fig=True,
        check_ai=False,
        student_name="李四乙",
        filename="路网可达性实训.docx",
        level=1,
        toc_mode="field",
        delivery_count=2,
        filename_regex=r"实训\.docx$",
        image_width=2100000,
        min_numbered=None,
    ),
    DomainCase(
        key="survey",
        domain="工程测量野外实习",
        software=("AdjustPro", "全站仪数据导出"),
        data_types=("导线观测手簿",),
        raw_headings=("任务与外业观测", "内业计算与精度", "实习总结"),
        summary_raw="实习总结",
        summary_paragraphs=3,
        summary_min=90,
        summary_max=420,
        min_total=140,
        banned=("→", "—", "–"),
        check_fig=True,
        check_ai=True,
        student_name="王五丙",
        filename="导线测量实习_第三组.docx",
        level=3,
        toc_mode="static",
        delivery_count=1,
        filename_regex=r"^导线测量实习_.+\.docx$",
        image_width=3100000,
        min_numbered=2,
    ),
)


def plain(raw: str) -> str:
    """Return heading text without numeric prefixes."""
    text = re.sub(r"^#{1,6}\s*", "", raw.strip())
    return re.sub(
        r"^[一二三四五六七八九十]+、\s*|^\d+(?:\.\d+)*[、.\s]+\s*", "", text
    ).strip()


def tiny_png(rgb: tuple[int, int, int] = (40, 120, 200)) -> bytes:
    """Return a valid solid-color 4x4 PNG using only stdlib."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + bytes(rgb) * 4 for _ in range(4))
    ihdr = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def write_json(path: Path, data: dict[str, Any]) -> Path:
    """Write UTF-8 JSON to disk and return its path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def summary_texts(case: DomainCase, count: int | None = None) -> list[str]:
    """Build macro ascending summary paragraphs matching case length rules."""
    pool = [
        "通过本轮训练完成了从资料准备到成果整理的整体流程，对各个环节之间的先后衔接和相互影响形成了比较完整的认识。",
        "在实际操作中逐步能够独立安排工作顺序、检查中间结果并核对输出质量，遇到差异时知道先回到原始记录查证。",
        "更深一层的收获是掌握了依据任务目标取舍证据的方法，明白详略安排和真实记录同样决定成果是否可靠。",
        "这套严谨求实的工作方法也为后续专业课程学习、野外实践和相关研究工作提供了切实可行的参考思路。",
    ]
    n = count or case.summary_paragraphs
    chosen = {
        1: [
            "通过本轮训练完成了整体流程并形成了可继续深化的方法框架，为后续学习提供了切实可行的参考思路。"
        ],
        2: [pool[0], pool[3]],
        3: [pool[0], pool[2], pool[3]],
        4: pool,
    }[n]
    texts = list(chosen)
    if case.digit_summary:
        texts[0] = texts[0][:-1] + "，其中TM8波段仅作为数据标识。"
    total_cjk = sum(len(re.findall(r"[\u4e00-\u9fff]", t)) for t in texts)
    assert case.summary_min <= total_cjk <= case.summary_max
    return texts


def ledger_json(case: DomainCase, *, fulfilled: bool) -> dict[str, Any]:
    """Build evidence ledger JSON payload."""
    items = [
        {
            "id": "E1",
            "statement": "完成核心处理流程",
            "source": "过程记录与输出文件清单",
            "status": "VERIFIED",
        }
    ]
    base = [
        ("P1", "完成数据读取与处理", "读取与处理"),
        ("P2", "给出关键结果与模型参数", "均方根误差"),
        ("P3", "完成精度验证与分布分析", "空间分布"),
    ]
    promises: list[dict[str, Any]] = []
    for pid, text, kw in base:
        promises.append(
            {
                "id": pid,
                "text": text,
                "keyword": kw,
                "status": "fulfilled" if fulfilled else "pending",
                "report_location": "过程与结果" if fulfilled else "",
            }
        )
    return {"items": items, "promises": promises}
