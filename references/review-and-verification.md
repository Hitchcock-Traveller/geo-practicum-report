# Review and Verification

Verification has four lanes: source evidence, prose/content review, mechanical audit and actual-artifact inspection. None can replace the others.

## Workflow state machine CLI (mandatory entry per SKILL.md Step 1)

`workflow.v1.json` is the sole stage and four-mode mapping table. `scripts/workflow_cli.py` drives it on `<report_dir>/.geo-report/workflow.json`:

```bash
python scripts/workflow_cli.py --help
python scripts/workflow_cli.py init --report-dir <dir> --report <dir>/report.docx --mode DRAFT --template <template.docx>
python scripts/workflow_cli.py resume --report-dir <dir>
python scripts/workflow_cli.py status --report-dir <dir> [--json]
python scripts/workflow_cli.py record --report-dir <dir> --artifact <key>=<path> --evidence <file>
python scripts/workflow_cli.py advance --report-dir <dir> [--stage <current_stage_id>]
python scripts/workflow_cli.py verify --report-dir <dir> [--json]
python scripts/workflow_cli.py reopen --report-dir <dir> --stage <stage_id_from_spec> --reason "<reason>"
```

Workflow CLI exit codes differ from standalone `report_cli.py`: `0` = command succeeded (including `CONDITIONAL` delivery and `resume` reporting drift); `1` = gate refusal (stage jump, missing artifact/evidence, illegal `n/a`, hard audit errors, frozen drift block, template rollback); `2` = missing/corrupt state, schema/workflow version or spec hash mismatch, or invalid input/config. Neither CLI modifies report files: `workflow_cli.py` only writes under `<dir>/.geo-report/`.

During DOCX audit the state machine calls `audit_document` (`report_audit.py`) in process with the profile-derived `AuditConfig`. Standalone CLI exit codes `0/1/2` and `SUMMARY_DIGITS_REVIEW` warning semantics are unchanged; in workflow audit exit `1` blocks `advance` while warnings pass audit but remain in the delivery manifest's unresolved items until adjudicated with `--adjudicate-warnings "<note>"`.

## Local audit CLI

Run from the `geo-practicum-report` skill directory:

```bash
python scripts/report_cli.py --help
python scripts/report_cli.py <report.md|report.txt|report.docx>
```

Optional custom rules:

```bash
python scripts/report_cli.py <report.docx> --config <rules.json>
python scripts/report_cli.py <report.docx> --student-name <name>
python scripts/report_cli.py <report.docx> --summary-min-cjk <N> --summary-max-cjk <N>
```

A negative CLI length value means “not set”. Prefer a per-report JSON config when several settings must be retained.

## Exit codes and findings

| Exit | Meaning | Required action |
|---|---|---|
| 0 | No hard findings | Review warnings and continue artifact inspection |
| 1 | Audit errors | Fix the named structural/style defects and rerun |
| 2 | Input or configuration error | Correct path, encoding, JSON or dependency issue |

Hard checks include required headings, summary presence, summary paragraph count, optional CJK limits, heading spacing for the current Markdown builder, banned literals, figure numbers, AI references and an optional student-name filename check.

`SUMMARY_DIGITS_REVIEW` is a warning. Satellite names such as `HJ-1B` can trigger it without being a result-number dump. Human review decides.

## Configuration

Start from `examples/audit-config.example.json` and change only what the current contract requires. `summary_min_cjk` and `summary_max_cjk` default to `null`; there is no universal summary length baked into the tool. `check_figure_numbers` and `check_ai_references` default to `true`; set either to `false` only when the current template or user explicitly overrides the default style.

Markdown and `.txt` audits do not import `python-docx`. A DOCX read imports it lazily; if the dependency is unavailable, the audit raises a typed input error and the CLI returns exit 2 instead of a traceback. The PEP 723 header also supports `uv run scripts/report_cli.py` in environments where `uv` dependency resolution is available; the verified local route is `python scripts/report_cli.py` with existing dependencies.

## Regression tests

Run from the skill directory:

```bash
python -m pytest -q
ruff check scripts tests
ruff format --check scripts tests
```

The suite contains positive and negative Markdown cases, DOCX integration cases and real CLI exit/help checks. It verifies that macro-level significance and an honestly stated unknown are not automatically rejected.

When changing the scanner, add a failing regression test first. A green suite is meaningful only if the corresponding bad input actually triggers the intended finding.

## External review protocol

1. Give reviewers the current template requirements, draft and evidence ledger, not an imagined ideal report.
2. Ask for exact quoted issues and their category: fact, source, missing coverage, density or taste.
3. Reopen original evidence before accepting fact/source changes.
4. Ask explicitly what was deleted too far and whether every figure/objective still has coverage.
5. Treat disagreements as unresolved judgment calls, not as votes that manufacture truth.
6. Preserve user-final wording outside the review scope.

## Actual DOCX inspection

At minimum verify:

- four required headings physically exist;
- summary has the required paragraph count and final sentence;
- body styles, numbering and figure widths match the current template;
- filename and forbidden symbols satisfy the contract;
- cover, TOC, representative figure pages and last page render correctly.

When `officecli` is available, use the user-established route:

```bash
officecli view <report.docx> screenshot --page <N> -o <page-N.png>
```

Read the saved image with the available visual tool. If the renderer omits the last page or reports a suspicious count, inspect explicit page numbers and use Word for the final TOC check. Never claim a visual check that was not actually performed.

## Delivery verdict

- **PASS**: evidence, content, hard audit and artifact checks complete; warnings adjudicated.
- **CONDITIONAL**: usable draft exists but named evidence, rendering or user checks remain.
- **BLOCKED**: core evidence or required sections are missing, or hard audit errors remain.

See `references/verification-log.md` for this skill's own measured baseline.
