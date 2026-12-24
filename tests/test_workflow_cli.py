"""Real subprocess tests for scripts/workflow_cli.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

from workflow_fixtures import DOMAIN_CASES, DomainCase

SKILL_ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from workflow_stages import default_init, load_now, stage_kwargs  # noqa: E402

CLI: Path = SKILL_ROOT / "scripts" / "workflow_cli.py"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=40,
        cwd=str(SKILL_ROOT),
    )


def to_cli_pairs(items: list[tuple[str, Path]]) -> list[str]:
    return [f"{k}={p}" for k, p in items]


def advance_cli(
    state: dict[str, Any], work: Path, case: DomainCase
) -> subprocess.CompletedProcess[str]:
    opts = stage_kwargs(state, work, case)
    args = ["advance", "--report-dir", str(state["report_dir"])]
    if opts.get("stage"):
        args += ["--stage", str(opts["stage"])]
    if opts.get("na"):
        args.append("--na")
    if opts.get("reason"):
        args += ["--reason", str(opts["reason"])]
    for k, p in opts.get("artifacts", []):
        args += ["--artifact", f"{k}={p}"]
    for p in opts.get("evidence", []):
        args += ["--evidence", str(p)]
    for k, p in opts.get("human_evidence", []):
        args += ["--human-evidence", f"{k}={p}"]
    if opts.get("warnings_note"):
        args += ["--adjudicate-warnings", str(opts["warnings_note"])]
    return run_cli(*args)


def test_cli_help_and_init_resume_status_verify(tmp_path: Path) -> None:
    help_res = run_cli("--help")
    assert help_res.returncode == 0
    assert "init" in help_res.stdout
    assert "resume" in help_res.stdout

    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "cli1", tmp_path / "cli1_work"
    tpl_case_dir = work
    from workflow_fixtures import make_template, profile_for  # noqa: PLC0415

    tpl = make_template(case, tpl_case_dir)
    _, ppath = profile_for(case, tmp_path / "cliprof")
    report = rdir / case.filename
    res = run_cli(
        "init",
        "--report-dir",
        str(rdir),
        "--report",
        str(report),
        "--mode",
        "DRAFT",
        "--template",
        str(tpl),
        "--profile",
        str(ppath),
    )
    assert res.returncode == 0, res.stderr
    # Second init fails (never overwrites state).
    dup = run_cli(
        "init", "--report-dir", str(rdir), "--report", str(report), "--mode", "DRAFT"
    )
    assert dup.returncode != 0

    r1 = run_cli("resume", "--report-dir", str(rdir))
    r2 = run_cli("resume", "--report-dir", str(rdir))
    assert r1.returncode == 0
    assert r2.returncode == 0
    assert r1.stdout == r2.stdout
    assert len(r1.stdout.strip()) <= 400
    assert len(r1.stdout) <= 400
    for label in ("当前阶段", "漂移", "下一步", "禁越", "必需产物"):
        assert label in r1.stdout

    st = run_cli("status", "--report-dir", str(rdir), "--json")
    assert st.returncode == 0
    assert json.loads(st.stdout)["current_stage"] == "INTAKE_CONTRACT"
    assert run_cli("verify", "--report-dir", str(rdir)).returncode == 0

    # Deliberate stage jump fails non-zero via CLI.
    jumped = run_cli("advance", "--report-dir", str(rdir), "--stage", "SUMMARY_FROZEN")
    assert jumped.returncode != 0
    # Advance stage 1 via CLI with staged files from record.
    state = load_now(rdir)
    opts = stage_kwargs(state, work, case)
    for k, p in opts["artifacts"]:
        assert (
            run_cli(
                "record", "--report-dir", str(rdir), "--artifact", f"{k}={p}"
            ).returncode
            == 0
        )
    for p in opts["evidence"]:
        assert (
            run_cli(
                "record", "--report-dir", str(rdir), "--evidence", str(p)
            ).returncode
            == 0
        )
    adv = run_cli("advance", "--report-dir", str(rdir))
    assert adv.returncode == 0, adv.stderr
    assert load_now(rdir)["stages"]["INTAKE_CONTRACT"]["status"] == "passed"


def test_cli_drift_restart_and_corrupt_exit_codes(tmp_path: Path) -> None:
    from docx import Document  # noqa: PLC0415

    from workflow_engine import advance_workflow  # noqa: PLC0415

    case = DOMAIN_CASES[2]
    rdir, work = tmp_path / "cli2", tmp_path / "cli2_work"
    default_init(rdir, work, case)
    # Advance stages 1..7 via in-process valid payloads, then drive CLI
    # resume/advance/verify/reopen.
    state = load_now(rdir)
    while state["current_stage"] != "DOCX_AUDIT":
        state = advance_workflow(stage_kwargs(state, work, case))
    rep = Path(state["report_path"])
    doc = Document(str(rep))
    doc.add_paragraph("篡改冻结后的报告。")
    doc.save(str(rep))

    rj = run_cli("resume", "--report-dir", str(rdir))
    assert rj.returncode == 0
    assert "漂移" in rj.stdout
    rj2 = run_cli("resume", "--report-dir", str(rdir))
    assert rj.stdout == rj2.stdout
    assert advance_cli(load_now(rdir), work, case).returncode != 0
    assert run_cli("verify", "--report-dir", str(rdir)).returncode != 0

    ropen = run_cli(
        "reopen",
        "--report-dir",
        str(rdir),
        "--stage",
        "SUMMARY_FROZEN",
        "--reason",
        "明确重开冻结阶段",
    )
    assert ropen.returncode == 0, ropen.stderr
    assert load_now(rdir)["frozen"] is None

    # Corrupt state file: resume/status/advance/verify all exit non-zero
    # cleanly without traceback.
    sp = rdir / ".geo-report" / "workflow.json"
    sp.write_text("{bad", encoding="utf-8")
    for sub in ("resume", "status", "advance", "verify"):
        res = run_cli(sub, "--report-dir", str(rdir))
        assert res.returncode != 0, sub
        assert "Traceback" not in res.stderr


def test_cli_full_end_to_end_walk(tmp_path: Path) -> None:
    case = DOMAIN_CASES[1]
    rdir, work = tmp_path / "cli_e2e", tmp_path / "cli_e2e_work"
    default_init(rdir, work, case)
    state = load_now(rdir)
    while state["current_stage"] is not None:
        res = advance_cli(state, work, case)
        assert res.returncode == 0, f"{state['current_stage']}: {res.stderr}"
        state = load_now(rdir)
    assert state["delivery_verdict"] == "PASS"
    assert run_cli("verify", "--report-dir", str(rdir)).returncode == 0
