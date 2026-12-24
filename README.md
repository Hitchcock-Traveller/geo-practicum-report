# geo-practicum-report

Reusable, anti-drift workflow skill for Chinese GIS, remote sensing, surveying, geography practicum and other geo-science experiment/practicum reports. It transfers the *method* of experiment-one's v1–v21 calibration (template controls form, evidence controls facts, objectives control completeness, user controls final wording) into a persistent ten-stage state machine — without hardcoding experiment-one's software names, section headings, page counts, figure counts, summary word counts or TOC page numbers.

## Use it for

- drafting a new report from a teacher template, process records, screenshots and result inventories (`DRAFT`);
- reviewing an existing Markdown/DOCX report with minimal verified changes and over-deletion checks (`REVIEW`);
- finalizing already-accepted content whose hashes and prior acceptance evidence are frozen (`FINALIZE`);
- merging individually accepted or hash-frozen reports and recalculating all static TOCs (`MERGE`).

It never fabricates missing experiments or numbers, never rewrites user-final wording, never auto-records user approval, and does not serve as an ENVI operation manual. Experiment-two-to-six reports are **not** modified by installing or upgrading this skill.

## Quick start

Run from this skill directory:

```bash
python scripts/workflow_cli.py --help
python scripts/workflow_cli.py init --report-dir <dir> --report <dir>/report.docx --mode DRAFT --template <template.docx>
python scripts/workflow_cli.py resume --report-dir <dir>
python scripts/workflow_cli.py status --report-dir <dir> --json
python scripts/workflow_cli.py record --report-dir <dir> --artifact <key>=<file> --evidence <source_file>
python scripts/workflow_cli.py advance --report-dir <dir>
python scripts/workflow_cli.py verify --report-dir <dir>
python scripts/workflow_cli.py reopen --report-dir <dir> --stage <STAGE_ID_FROM_SPEC> --reason "<reason>"
```

Standalone audit (`report_audit` library and `report_cli.py`) is unchanged:

```bash
python scripts/report_cli.py --help
python scripts/report_cli.py <report.md|report.txt|report.docx> [--config examples/audit-config.example.json]
```

## Fixed workflow truth source and persistent state

- **Single stage table:** `references/workflow.v1.json` is the only definition of stage IDs, order, goals, required inputs, required outputs, pass conditions, machine checks and `n/a` conditions, plus the four-mode mandatory/skippable mapping. `SKILL.md` and this README intentionally do **not** list stage IDs so prose cannot drift from code.
- **State file per report:** `<report_dir>/.geo-report/workflow.json` stores schema and workflow versions + spec file SHA-256, mode, report path, template path & SHA-256, profile, evidence list, human evidence list, current stage, per-stage status/artifacts/evidence/reason/timestamps, frozen summary/user-text/report hashes, delivery verdict and an append-only event log.
- **Resume receipt:** `resume` rebuilds a deterministic receipt under 400 characters from disk containing current stage, drift status, single next action, forbidden-to-bypass gates and required artifact keys. Re-running it in a fresh process returns identical text without modifying state or report files.
- **Drift guards:**
  - template SHA-256 change rolls state back to template baseline on `advance` (and fails that call non-zero so the baseline is re-measured);
  - after summary freeze, any change to report file, summary text inside the report or frozen user text file blocks `advance` and `verify` and is flagged by `resume`/`status`, until explicitly `reopen`ed at summary freeze (or an earlier stage) with `--reason`;
  - `n/a` requires mode allowance, non-empty `reason` and verified `evidence` files, plus frozen hashes and prior acceptance files for FINALIZE body skips;
  - state commands write **only** inside `<report_dir>/.geo-report/` (state JSON, machine-written audit and delivery manifest JSON). They never modify report bodies and never fabricate user/Word/independent-review evidence.

## Profiles

Pass a per-report JSON with `init --profile <profile.json>` (see `examples/workflow-profile.example.json`). Unknown keys are rejected (`extra="forbid"`). Key fields:

| Group | Profile fields |
|---|---|
| Domain & software/data | `domain`, `software` (list), `data_types` (list) — descriptive metadata entering intake/ledger, never code branches |
| Template | `template_path` (or `--template`), `toc_mode` (`static`/`field`); measured template headings/summary rules are machine-verified at baseline |
| Structure & summary | `required_headings`, `summary_heading`, `summary_paragraphs`, `summary_min_cjk`, `summary_max_cjk`, `summary_must_be_last` |
| Length & symbols | `min_total_cjk`/`max_total_cjk`, `banned_literals`, `check_figure_numbers`, `check_ai_references` |
| Filename & deliverables | `student_name`, `filename_regex` (report filename), `delivery_count` (deliverable count) |
| Layout checks | `check_heading_style`, `check_image_width`, `allowed_image_widths_emu`, `image_width_tolerance_emu`, `body_font_pt`, `min_numbered_paragraphs`, `min_figures` |
| Render & merge | `render_roles` (default `cover`, `toc`, `figure_page`, `last_page`), `merge_items` (`path`, `sha256`, `accepted`/`frozen`) |

Different fields belong in different tiers: `profile` explicit non-null value > measured template baseline (for headings, summary heading/paragraph count, TOC mode) > legacy `AuditConfig` default (fallback only). Length bounds default to `null` — multipliers such as `1.45` are never computed. With no template, `layout_pending_confirmation` is forced true and delivery can at most return `CONDITIONAL` with `版式/篇幅待用户确认`.

## Exit codes

- `workflow_cli.py`: `0` = command succeeded (includes the final delivery stage completing with `CONDITIONAL` verdict and `resume`/`status` reporting drift, which is shown in output); `1` = gate refusal (stage jump, missing artifact/evidence, illegal `n/a`, hard audit error, frozen-hash drift block, template rollback, order integrity failure); `2` = state missing/corrupt, schema/workflow version or spec hash mismatch, missing `report_dir`/state path, invalid profile/config/input JSON.
- `report_cli.py` (unchanged): `0` = no hard findings (warnings still printed), `1` = report audit errors, `2` = input/config error.

## Directory

- `SKILL.md`: mandatory Step 1 `init`/`resume` entry, workflow execution discipline, delivery verdict rules and output template (<250 lines).
- `references/workflow.v1.json`: sole stage and mode mapping definition.
- `references/workflow-provenance.md`: per-stage provenance to retrospective, rules list and STATE (no duplicated duty table).
- `references/`: evidence, style, review/verification, merge, troubleshooting and `verification-log.md` guides.
- `scripts/audit_config.py`, `report_audit.py`, `report_cli.py`: unchanged standalone audit configuration, library and CLI.
- `scripts/workflow_cli.py`: thin argparse CLI for `init`, `resume`, `status`, `advance`, `record`, `verify`, `reopen`.
- `scripts/workflow_*.py`: small focused modules (spec, profile, docx measurement, evidence, state, init, record, engine, inspect, resume, gates and delivery), each <250 pure LOC.
- `tests/test_report_audit.py`: original 23 audit tests (unchanged).
- `tests/test_workflow_*.py` and `tests/workflow_*.py`: workflow, drift, mode, three-domain generality, anti-hardcoding and CLI subprocess tests.
- `decisions.md`: append-only 4-tuple decision log.

## Verify the skill

From this directory (`ruff` binary on this machine is at `C:\Users\rog\.local\bin\ruff.exe`; prepend that folder to `PATH` if `ruff` is not on `PATH`):

```bash
python -m pytest -q
ruff check scripts tests
ruff format --check scripts tests
```

In a window where the built-in `lsp_diagnostics` tool is enabled, run it on `scripts` and `tests`. In a reduced-profile window without built-in LSP tools, talk stdio LSP directly to the already-installed `ruff server` and bundled `pyright-langserver.js` (with canary sensitivity checks — see `references/verification-log.md` for the exact procedure and outputs). Also run `check-no-excuse-rules.py` on changed Python files.

## Scope boundary

Experiment-one's 23 pages, 36 figures, `414±50` summary, `1.45x` ratio, sentence-length statistics and `3/3/4/23` TOC are **never** defaults or thresholds. Every report re-measures its own current teacher template and produces its own profile, baseline and verification evidence. Creating an ENVI skill remains deferred until all six experiments and 11 reports are complete.
