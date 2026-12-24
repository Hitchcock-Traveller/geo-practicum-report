#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.13", "python-docx>=1.2"]
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. Audit from the skill root with existing dependencies:
#      python scripts/report_cli.py <report> [--config rules.json]
#      (report may be .md, .txt or .docx)
# 3. Or let uv resolve the declared dependencies:
#      uv run scripts/report_cli.py <report> [--config rules.json]
# 4. Optional overrides:
#      --student-name NAME --summary-min-cjk N --summary-max-cjk N
# ──────────────────

"""Command-line adapter for the practicum report audit library."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, ValidationError

from audit_config import AuditConfig, AuditInputError, ConfigOverrides
from report_audit import audit_document

if TYPE_CHECKING:
    from collections.abc import Sequence


class _CliInput(BaseModel):
    model_config = ConfigDict(frozen=True)

    input_path: Path
    config: str = ""
    student_name: str = ""
    summary_min_cjk: int = -1
    summary_max_cjk: int = -1


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit Markdown, plain-text and DOCX practicum reports.",
        allow_abbrev=False,
    )
    parser.add_argument("input_path", type=Path)
    parser.add_argument(
        "--config", default="", help="JSON rule file; empty means defaults"
    )
    parser.add_argument("--student-name", default="")
    parser.add_argument("--summary-min-cjk", type=int, default=-1)
    parser.add_argument("--summary-max-cjk", type=int, default=-1)
    return parser


def _load_config(config_path: Path | None, overrides: ConfigOverrides) -> AuditConfig:
    base = AuditConfig()
    if config_path is not None:
        base = AuditConfig.model_validate_json(config_path.read_text(encoding="utf-8"))
    updates: dict[str, str | int] = {}
    if overrides.student_name is not None:
        updates["student_name"] = overrides.student_name
    if overrides.minimum is not None:
        updates["summary_min_cjk"] = overrides.minimum
    if overrides.maximum is not None:
        updates["summary_max_cjk"] = overrides.maximum
    return AuditConfig.model_validate({**base.model_dump(), **updates})


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return 0 for pass, 1 for audit errors, 2 for input errors."""
    parser = _argument_parser()
    args = _CliInput.model_validate(vars(parser.parse_args(argv)))
    if not args.input_path.is_file():
        parser.error(f"not a readable file: {args.input_path}")
    config_path = Path(args.config) if args.config else None
    if config_path is not None and not config_path.is_file():
        parser.error(f"not a readable config: {config_path}")
    overrides = ConfigOverrides(
        args.student_name or None,
        args.summary_min_cjk if args.summary_min_cjk >= 0 else None,
        args.summary_max_cjk if args.summary_max_cjk >= 0 else None,
    )
    try:
        rules = _load_config(config_path, overrides)
        report = audit_document(args.input_path, rules)
    except (OSError, UnicodeError, ValidationError, AuditInputError) as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        return 2
    for finding in report.findings:
        level = "WARN" if finding.warning else "ERROR"
        print(f"{level} {finding.code}: {finding.message}")
    print(f"METRICS: {report.metrics}")
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
