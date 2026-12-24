---
name: geo-practicum-report
description: >
  Create, revise, audit and merge Chinese GIS, remote sensing, surveying and geo-science experiment/practicum reports with a fixed anti-drift ten-stage state machine, template measurement, evidence ledgers, restrained natural prose, macro-level summaries and verifiable DOCX delivery gates. Trigger on "GIS实验报告", "遥感实习报告", "测绘实习报告", "地理实训报告", "地学实习报告", "按老师模板写报告", "复审这份实习报告", "压缩报告但别删过头", "实验总结怎么写", "多份报告合并目录页码", "write my GIS lab report", "review my remote sensing practicum report". Also trigger when a user supplies screenshots/result inventories and asks for a report, wants to remove AI-ish or defensive wording without deleting justified significance, or needs to turn ENVI/QGIS/CASS/ArcGIS/field-survey work into a truthful student report. Not for journal manuscripts, generic essays, data processing without a report deliverable, or automatic fabrication of missing experiments.
version: 2.0.0
---

# Geo Practicum Report

## Commander's Intent

Produce a report a student can defend line by line: the current teacher's template controls form, original evidence controls facts, the stated objectives control completeness, and the user controls final wording. State on disk controls where the work is — never rely on conversation memory to know which stage you are in or whether a summary is frozen.

The **sole stage table and four-mode mapping** live in `references/workflow.v1.json`. Do not copy or paraphrase a competing stage list into instructions, notes or summaries; read current stage duties and gates from that JSON and from the runtime `resume` receipt.

## Step 1: Mandatory entry — init or resume BEFORE any report work

**Hard rule (法, not advice):** For *every* report task — drafting, reviewing, finalizing or merging, including multi-turn or cross-session continuation — first establish or resume workflow state on disk. **Do not write, rewrite, compress, summarize or merge any report body before `init` or `resume` has succeeded.** If either command exits non-zero, stop report work and fix the reported input/state problem first.

Locate state at `<report_dir>/.geo-report/workflow.json`:

1. State file **does not exist** → run `init` (choose mode explicitly; `MERGE` only on explicit user request):

```bash
python scripts/workflow_cli.py init --report-dir <report_dir> --report <report_dir>/report.docx --mode DRAFT --template <template.docx>
python scripts/workflow_cli.py init --report-dir <review_dir> --report <existing_report.docx> --mode REVIEW --profile <profile.json>
```

2. State file **already exists** → run `resume` (never re-run `init`, which refuses to overwrite an existing state):

```bash
python scripts/workflow_cli.py resume --report-dir <report_dir>
```

| Mode | Use when | Default output and policy |
|---|---|---|
| DRAFT | Template, process records, screenshots or inventories exist, no accepted draft | Full ordered stage execution; evidence ledger, draft, audits and delivery manifest |
| REVIEW | An existing Markdown/DOCX draft must be reviewed | Full ordered stage execution with ledger and baseline re-verified; stage 4 outputs review revision plus revision notes |
| FINALIZE | Content already accepted with frozen hashes and prior acceptance evidence | Body stages may be `n/a` with reason + evidence + freeze + acceptance; intake, DOCX audit, page verification and delivery are mandatory |
| MERGE | Multiple individually accepted or hash-frozen reports must become one document | Each source validated at init; intake, page verification and delivery mandatory; all static TOCs recalculated after merge |

When the user gives no mode: REVIEW for an existing report, otherwise DRAFT; MERGE only when explicitly requested. Mode skip rules and mandatory sets are machine-enforced from `references/workflow.v1.json`.

Probe the runtime instead of assuming tool availability:

```bash
python -c "import importlib.util, shutil; print('python-docx', bool(importlib.util.find_spec('docx'))); print('officecli', shutil.which('officecli') or 'NOT_FOUND')"
python scripts/workflow_cli.py --help
python scripts/report_cli.py --help
```

Runtime decision tree:

1. `python-docx` available → measure templates, build and audit DOCX in process; otherwise work on Markdown and require Word/PDF visual verification before delivery.
2. `officecli` available → render explicit pages to image files and inspect those images; otherwise render in Word/PDF manually and record what was actually inspected.
3. External reviewers available → use them as optional critics; otherwise use local adjudication. No model is a fact authority.
4. Missing evidence → keep structure moving where allowed, mark affected claims `UNKNOWN` with disposition in the evidence ledger, and never let unverified final assertions reach `PASS`.

**Exit gate:** `init` or `resume` exited `0`, state file path is known, mode and drift status are explicit. Read `references/workflow.v1.json` and `references/workflow-provenance.md`.

## Step 2: Read the resume receipt and rule contract

At session start, after any context compaction, and before every body edit, run `resume` (or `status`) and trust the disk receipt over memory:

- The receipt (always under 400 characters) reports **current stage**, **whether drift exists**, the **single next action**, **gates that must not be bypassed**, and **required artifact keys** for this mode.
- Look up the current stage's `goal`, `required_inputs`, `required_outputs`, `pass_conditions` and `na_condition` directly in `references/workflow.v1.json` — never from a copied checklist.
- Rules still separate into three levels:

| Level | Examples | How to apply |
|---|---|---|
| User decisions | exact final wording, template priority, forbidden symbols, macro summary, filename without student name | Binding until the user changes them; frozen wording is never rewritten |
| Template measurements | section headings, styles, numbering, image width, summary paragraph count and length, TOC form | Re-measure every report from the current template; never inherit another report's numbers |
| Assistant recommendations | review workflow, evidence ledger discipline, scan checks | Optional where not machine-gated; disclose and never turn historical estimates into universal thresholds |

If **no template** exists: legacy audit defaults apply only as a fallback (or explicit profile settings), `layout_pending_confirmation` is forced true, and delivery can at best be `CONDITIONAL` with `版式/篇幅待用户确认` — never `PASS`. Do not force four section headings or three summary paragraphs onto a template or profile that specifies a different structure.

**Exit gate:** receipt current stage and required artifact keys match `status --json`; rule level conflicts are shown, not silently resolved.

## Step 3: Do the current stage's real work, then record and advance

Run from the skill directory. Attach stage outputs with `--artifact KEY=PATH` (keys from `required_outputs` in `workflow.v1.json`) and traceable source files with `--evidence PATH`. Stage work may also be staged ahead of time with `record`:

```bash
python scripts/workflow_cli.py record --report-dir <report_dir> --artifact <key>=<file> --evidence <source_file>
python scripts/workflow_cli.py advance --report-dir <report_dir>
python scripts/workflow_cli.py status --report-dir <report_dir> --json
python scripts/workflow_cli.py verify --report-dir <report_dir>
```

`advance` only advances `current_stage`; passing a different `--stage` fails (non-zero). Do the substantive report craft according to the reference files, never to game a scanner:

- **Evidence and promises** (`references/evidence-and-content.md`): every operation, number, figure and conclusion has source and status (`VERIFIED`/`INFERRED`/`UNKNOWN`/`USER_WORDING`); convert objectives into promises and discharge each promise in the body with a location and keyword evidence.
- **Body coverage and minimal review**: satisfy the promise list; for REVIEW preserve existing structure and change only verified issues.
- **Density and factual revision** (`references/style-and-layout.md`): retract parameters already shown in screenshots, repetitive retry/rework logs, fatigue/time narration and sourceless claims; keep method-relevant anomalies, alternatives, key equations/validation results and honest `具体原因未确定` where that is where investigation stopped. Never fabricate one-pass success, never blame the student for an assistant/source mistake, never generalize one site to a whole region. `1.45x`, fixed longest-paragraph caps, sentence standard deviation, fixed lead-in quotas, `23页/36图/414±50/3/3/4/23` are **not** universal thresholds.
- **Review adjudication**: classify every external/user/scanner comment into `fact`, `evidence`, `coverage`, `density` or `style`. Apply non-style changes only when backed by evidence or user acceptance; style changes only when accepted by the user. Explicitly check over-deletion (`over_deletion_checked`, `over_deleted`, `coverage_intact`).
- **Macro summary and freeze**: write separately, ascending (whole-task understanding → capability and connections → transferable method and significance for later study/research), without result-number dumps or pit details. Caution targets unverified facts — it does not delete justified significance. Once frozen, summary text, user wording file and report hashes are guarded against any later drift.

**Exit gate:** each `advance` exits `0` and moves `current_stage` forward (or leaves `current_stage` unchanged only on a failed `n/a`/gate attempt — a non-zero `advance` is never treated as progress). `verify` reports no integrity issues for completed stages.

## Step 4: Audit the real DOCX, verify rendered pages and respect drift/reopen rules

**DOCX audit and rendered pages:**

1. Ensure `report` in state points to the actual final `.docx`. DOCX audit calls `report_audit.audit_document` with profile-driven `AuditConfig` and preserves its semantics: exit `0` (no hard errors, warnings possible), `1` (hard errors → workflow blocks non-zero), `2`/typed `AuditInputError` (bad input → workflow non-zero). Warnings such as `SUMMARY_DIGITS_REVIEW` never auto-fail DOCX audit, but unadjudicated warnings block `PASS` later — record explicit review with `--adjudicate-warnings "..."`.
2. Profile controls `required_headings`, `summary_heading`, `summary_paragraphs`, `summary_min_cjk`/`max`, `banned_literals`, `check_figure_numbers`, `check_ai_references`, `student_name`, `filename_regex`, layout checks and `delivery_count`. Standalone audit remains available:

```bash
python scripts/report_cli.py <report.docx> [--config rules.json]
```

3. Render pages (for example `officecli view <report.docx> screenshot --page <N> -o <page-N.png>` when `officecli` exists), then **inspect each image** and build `render_evidence.json` with `role`, `page_number`, `inspected: true`, `observed_note` and real `image_path` for every role in `profile.render_roles` (default `cover`, `toc`, `figure_page`, `last_page`). Never trust a renderer's self-reported total page count.
4. For a **static TOC**, record explicit human Word-pagination evidence (`--human-evidence word_pagination=<file>`) — never auto-create it. In `MERGE`, also supply `toc_recalc` JSON showing all static TOCs were recalculated after merging.

**Drift and reopen rules (anti-drift core):**

- **Template hash changed:** `advance` rolls state back to the template baseline stage (look up its ID in `workflow.v1.json`) and exits non-zero. Re-measure the current template and continue from there.
- **Frozen summary/user text/report changed after summary freeze:** `resume` and `status` report drift (`resume` still exits `0` so you get the receipt); `advance` and `verify` exit non-zero. State is never silently re-frozen.
- **Explicit reopen is the only way out of a freeze block:**

```bash
python scripts/workflow_cli.py reopen --report-dir <report_dir> --stage <summary_freeze_stage_id_from_spec> --reason "<user-approved reason>"
```

Reopening a stage resets that stage and all later stages and never touches report files. Reopening a stage *after* summary freeze does **not** clear freeze — you must explicitly reopen summary freeze (or an earlier stage) to revise frozen wording. Read exact stage IDs from `references/workflow.v1.json`.

**Exit gate:** hard audit errors zero; rendered page images exist and were actually inspected; no unresolved drift on template or frozen hashes; `verify` exits `0` (or explains integrity issues).

## Step 5: `n/a` and delivery verdict discipline

`n/a` is not a free skip. On `advance --na` you must pass non-empty `--reason` and at least one existing `--evidence PATH`, and the stage must be in `workflow.v1.json` `modes.<MODE>.na_allowed_stages` (never in `mandatory_stages`). FINALIZE body `n/a` additionally requires frozen hashes and prior `--acceptance` files. State files claiming illegal or reason-less `n/a` fail `verify`.

Delivery writes `.geo-report/artifacts/delivery_manifest.json` and sets `delivery_verdict`:

| Verdict | When returned | Workflow state outcome |
|---|---|---|
| `PASS` | Audit exit 0 with summary present and last paragraph matching summary end; frozen hashes match; all required render roles inspected; static-TOC Word pages human evidence present; deliverables ≥ `profile.delivery_count` with compliant names; warnings adjudicated; zero unverified final claims; explicit `user_acceptance` human evidence recorded; layout confirmed | Final stage `passed`, exit `0` |
| `CONDITIONAL` | Deliverables real and audit/render gates hold, but layout pending (no template), warnings not yet adjudicated, unverified final assertions recorded or user acceptance evidence missing | Final stage `passed` with `delivery_verdict=CONDITIONAL`, exit `0`; unresolved items listed verbatim in manifest — **never report as PASS** |
| `BLOCKED` | Hard audit errors, missing summary, unchecked rendering, missing deliverables / count shortfall or frozen-hash mismatch | Final stage `blocked`, manifest written with blockers, `advance` exits non-zero |

## Step 6: Report outcomes with evidence (output template)

Return exactly these numbered sections (Chinese by default, matching the user's language):

1. **结论 (Verdict)**: `PASS`, `CONDITIONAL` or `BLOCKED`, plus `mode`; must equal `delivery_manifest.json` `verdict` — never upgrade `CONDITIONAL` to `PASS` in prose.
2. **产物 (Artifacts)**: exact paths to final report/deliverables, `workflow.json`, `delivery_manifest.json`, audit result JSON and render evidence JSON.
3. **实质修改 (Substantive changes)**: verified content/density/summary changes made and why (cite evidence or user decision); omit sales talk.
4. **验证 (Verification)**: real commands run (`init`/`resume`/`advance`/`report_cli.py`/`verify`) with their actual exit codes and warning adjudication notes.
5. **未决事项 (Unresolved items)**: copy manifest `unresolved_items` verbatim plus pending Word page checks or user confirmations; if `BLOCKED` or `CONDITIONAL`, state why PASS is not allowed.
6. **下一步唯一动作 (Single next action)**: the smallest next useful step (normally `resume --report-dir ...` or resolving one named unresolved item). Do not auto-expand into another report, create an ENVI skill or declare all course work finished.

## Defaults

| Parameter | Default | Rationale |
|---|---|---|
| Mode | REVIEW if `--report` exists, else DRAFT; MERGE only on request | Matches explicit-request boundary for merging |
| State entry | Mandatory `init` (no state) or `resume` (existing state) before body work | Prevents cross-session stage drift and memory-based progress claims |
| Structure | Measured from current template (`profile` explicit override wins); legacy `AuditConfig` defaults only when template/profile omits them | Template controls form; avoids hardcoding one report's four headings |
| Summary | `profile` or template-measured paragraph count; default legacy 3 ascending paragraphs only when no measurement | Keeps macro progression without forcing 3 onto different templates |
| Length bounds | `null` (no universal CJK ceiling/multiplier) | Rejects `1.45x` and `414±50` overfitting; per-report profile or user sets bounds |
| Symbols | `AuditConfig` defaults (`banned_literals`, figure-number and AI-reference checks true) unless profile overrides | Preserves existing user defaults while letting a teacher template opt out via profile |
| Filename | No `student_name` in deliverable names; `filename_regex` optional per profile | User decision + flexible per-course naming |
| Audit thresholds / switches | `examples/audit-config.example.json` and `examples/workflow-profile.example.json` | Machine-readable defaults for standalone audit and workflow profile |
| Output language | Chinese (report prose follows current teacher template language) | Chinese practicum convention with template override |
| No template | Legacy default structure + `layout_pending_confirmation=true` → max `CONDITIONAL` | Never silently claim unconfirmed layout is final |
| External review | Optional candidate issues only; user-final wording excluded from review | Models find defects; user decides voice and final wording |
| Retry limit | Change approach after a failure; stop and report real error after 2 no-gain failures | Prevents shotgun edits and test gaming |
| Final approval | User approves final wording (`user_acceptance` evidence) and static TOC Word pages (`word_pagination` evidence) | Human-only decisions cannot be auto-forged by state machine |

## Reference Files

- `references/workflow.v1.json` — **sole stage table** and four-mode mapping consumed by code and state machine.
- `references/workflow-provenance.md` — per-stage mapping to experiment-one retrospective, rules list and STATE, with anti-overfitting boundaries.
- `references/evidence-and-content.md` — evidence ledger, commitment matrix, provenance types and uncertainty rules.
- `references/style-and-layout.md` — user decisions vs template measurements, body density and summary progression.
- `references/review-and-verification.md` — standalone audit CLI, workflow CLI reference, reverse tests and rendering protocol.
- `references/merge-and-handoff.md` — multi-report merge preconditions, TOC recalculation and handoff manifest.
- `references/troubleshooting.md` — failure symptoms, workflow error codes and bounded recovery.
- `references/verification-log.md` — actual commands, outputs, TDD red/green and independent review records for this skill.
- `examples/workflow-profile.example.json` — valid profile template for `init --profile`.
