#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.13", "python-docx>=1.2"]
# ///

# ─── How to run (from skill root with existing dependencies) ───
#   python scripts/workflow_cli.py --help
#   python scripts/workflow_cli.py init --report-dir D --report D/r.docx
#   python scripts/workflow_cli.py init --report-dir D --report D/r.docx
#       optional: --template t.docx --profile p.json
#   python scripts/workflow_cli.py resume --report-dir D
#   python scripts/workflow_cli.py status --report-dir D [--json]
#   python scripts/workflow_cli.py record --report-dir D --artifact k=p
#   python scripts/workflow_cli.py advance --report-dir D [--na --reason R]
#   python scripts/workflow_cli.py verify --report-dir D
#   python scripts/workflow_cli.py reopen --report-dir D --stage ID --reason "..."
# Exit codes: 0 ok (incl. CONDITIONAL); 1 gate refusal; 2 input error.
# ─────────────────────────────────────────────────────────────

"""CLI adapter for the fixed ten-stage anti-drift practicum report workflow."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from workflow_engine import (
    advance_workflow,
    init_workflow,
    record_workflow,
    reopen_workflow,
)
from workflow_inspect import resume_info, status_snapshot, verify_state
from workflow_spec import (
    WorkflowError,
    fail,
    load_json_file,
    load_spec,
    stage_by_id,
    state_path,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


def _pairs(items: list[str]) -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for raw in items:
        key, sep, val = raw.partition("=")
        if not sep or not key.strip() or not val.strip():
            fail("BAD_KEY_VALUE", f"expected KEY=VALUE, got: {raw}", 2)
        out.append((key.strip(), Path(val.strip())))
    return out


def _init_sub(sub: argparse._SubParsersAction) -> None:
    pi = sub.add_parser("init", allow_abbrev=False, help="Initialize workflow state")
    pi.add_argument("--report-dir", type=Path, required=True)
    pi.add_argument("--report", type=Path, required=True)
    pi.add_argument(
        "--mode", choices=["DRAFT", "REVIEW", "FINALIZE", "MERGE"], default=None
    )
    pi.add_argument("--template", type=Path, default=None)
    pi.add_argument("--profile", type=Path, default=None)
    pi.add_argument("--evidence", action="append", type=Path, default=[])
    pi.add_argument("--acceptance", action="append", type=Path, default=[])
    pi.add_argument("--source-report", action="append", type=Path, default=[])
    pi.add_argument("--deliverable", action="append", type=Path, default=[])
    pi.add_argument("--human-evidence", action="append", default=[])


def _query_subs(sub: argparse._SubParsersAction) -> None:
    for name, desc in (
        ("resume", "Print <=400-char receipt"),
        ("status", "Status"),
        ("verify", "Verify"),
    ):
        ps = sub.add_parser(name, allow_abbrev=False, help=desc)
        ps.add_argument("--report-dir", type=Path, required=True)
        ps.add_argument("--json", action="store_true")


def _mutate_subs(sub: argparse._SubParsersAction) -> None:
    pa = sub.add_parser("advance", allow_abbrev=False, help="Advance current stage")
    pa.add_argument("--report-dir", type=Path, required=True)
    pa.add_argument("--stage", default=None)
    pa.add_argument("--na", action="store_true")
    pa.add_argument("--reason", default="")
    pa.add_argument("--adjudicate-warnings", default="")
    pa.add_argument("--artifact", action="append", default=[])
    pa.add_argument("--evidence", action="append", type=Path, default=[])
    pa.add_argument("--human-evidence", action="append", default=[])

    pr = sub.add_parser("record", allow_abbrev=False, help="Record evidence/artifacts")
    pr.add_argument("--report-dir", type=Path, required=True)
    pr.add_argument("--stage", default=None)
    pr.add_argument("--report", type=Path, default=None)
    pr.add_argument("--deliverable", action="append", type=Path, default=[])
    pr.add_argument("--acceptance", action="append", type=Path, default=[])
    pr.add_argument("--unverified-claim", action="append", default=[])
    pr.add_argument("--resolve-claim", action="append", default=[])
    pr.add_argument("--adjudicate-warnings", default="")
    pr.add_argument("--artifact", action="append", default=[])
    pr.add_argument("--evidence", action="append", type=Path, default=[])
    pr.add_argument("--human-evidence", action="append", default=[])

    pro = sub.add_parser("reopen", allow_abbrev=False, help="Explicitly reopen stage")
    pro.add_argument("--report-dir", type=Path, required=True)
    pro.add_argument("--stage", required=True)
    pro.add_argument("--reason", required=True)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Anti-drift workflow CLI for geo/GIS/RS/surveying reports.",
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _init_sub(sub)
    _query_subs(sub)
    _mutate_subs(sub)
    return parser


def _cmd_init(args: argparse.Namespace) -> int:
    prof = load_json_file(args.profile, "PROFILE_FILE_INVALID") if args.profile else {}
    state = init_workflow(
        {
            "report_dir": args.report_dir,
            "report": args.report,
            "mode": args.mode,
            "template": args.template,
            "profile": prof,
            "evidence": args.evidence,
            "acceptance": args.acceptance,
            "source_reports": args.source_report,
            "deliverables": args.deliverable,
            "human_evidence": _pairs(args.human_evidence),
        }
    )
    sp = state_path(Path(state["report_dir"]))
    print(f"INIT_OK mode={state['mode']} stage={state['current_stage']} state={sp}")
    return 0


def _cmd_advance(args: argparse.Namespace) -> int:
    state = advance_workflow(
        {
            "report_dir": args.report_dir,
            "stage": args.stage,
            "na": args.na,
            "reason": args.reason,
            "artifacts": _pairs(args.artifact),
            "evidence": args.evidence,
            "human_evidence": _pairs(args.human_evidence),
            "warnings_note": args.adjudicate_warnings,
        }
    )
    extra = (
        f" verdict={state['delivery_verdict']}" if state.get("delivery_verdict") else ""
    )
    print(f"ADVANCE_OK current_stage={state['current_stage']}{extra}")
    return 0


def _cmd_record(args: argparse.Namespace) -> int:
    record_workflow(
        {
            "report_dir": args.report_dir,
            "stage": args.stage,
            "report": args.report,
            "artifacts": _pairs(args.artifact),
            "evidence": args.evidence,
            "human_evidence": _pairs(args.human_evidence),
            "deliverables": args.deliverable,
            "acceptance": args.acceptance,
            "unverified_claims": args.unverified_claim,
            "resolve_claims": args.resolve_claim,
            "warnings_note": args.adjudicate_warnings,
        }
    )
    print("RECORD_OK")
    return 0


def _cmd_resume(args: argparse.Namespace) -> int:
    receipt, info = resume_info(args.report_dir.resolve())
    print(json.dumps(info, ensure_ascii=False, indent=2) if args.json else receipt)
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    snap = status_snapshot(args.report_dir.resolve())
    if args.json:
        print(json.dumps(snap, ensure_ascii=False, indent=2))
        return 0
    print(
        "MODE:",
        snap["mode"],
        "STAGE:",
        snap["current_stage"],
        "VERDICT:",
        snap["delivery_verdict"],
    )
    drift_line = (
        f"DRIFT: YES {'; '.join(snap['drift'])}"
        if snap["drift_detected"]
        else "DRIFT: NO"
    )
    print(drift_line)
    for sid, st in snap["stage_statuses"].items():
        print(f"  {sid}: {st}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    issues = verify_state(args.report_dir.resolve())
    if args.json:
        print(
            json.dumps(
                {"ok": not issues, "issues": issues}, ensure_ascii=False, indent=2
            )
        )
        return 0 if not issues else 1
    for item in issues:
        print(f"VERIFY_ISSUE: {item}", file=sys.stderr)
    if not issues:
        print("VERIFY_OK")
    return 0 if not issues else 1


def _cmd_reopen(args: argparse.Namespace) -> int:
    stage_by_id(load_spec(), args.stage)
    state = reopen_workflow(
        {"report_dir": args.report_dir, "stage": args.stage, "reason": args.reason}
    )
    cleared = state["frozen"] is None
    print(f"REOPEN_OK stage={state['current_stage']} frozen_cleared={cleared}")
    return 0


_HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "init": _cmd_init,
    "advance": _cmd_advance,
    "record": _cmd_record,
    "resume": _cmd_resume,
    "status": _cmd_status,
    "verify": _cmd_verify,
    "reopen": _cmd_reopen,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run workflow CLI: 0 success, 1 gate refusal, 2 input/state/version error."""
    args = _parser().parse_args(argv)
    try:
        code = _HANDLERS[args.command](args)
    except WorkflowError as exc:
        print(f"ERROR {exc.code}: {exc.detail}", file=sys.stderr)
        return exc.exit_code
    except (OSError, ValueError) as exc:
        print(f"ERROR INPUT_ERROR: {exc}", file=sys.stderr)
        return 2
    return code


if __name__ == "__main__":
    raise SystemExit(main())
