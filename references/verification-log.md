# Verification Log

> Baseline: 2026-12-24 (v1.0.0 archive), Windows, Python 3.12.10. All upgrade entries below were actually executed from the skill directory (`C:\Users\rog\.config\opencode\skills\geo-practicum-report`) on 2026-12-24 with raw UTF-8 stdout/stderr captured into `references/workflow-evidence/`. No failure was masked with `|| true`, skipped tests or weakened assertions.

## v1.0.0 baseline (before upgrade, 2026-12-24)

- `SKILL.md` was 174 lines, 8 prose steps, no persistent workflow state.
- Pre-edit baseline `python -m pytest -q`: `23 passed in 0.99s` (and re-confirmed during TDD Red in `references/workflow-evidence/tdd-red-baseline23.txt`: `23 passed in 1.06s`, exit 0).
- Original production files `audit_config.py` (62 pure LOC), `report_audit.py` (213), `report_cli.py` (70) and original test `tests/test_report_audit.py` (172 pure LOC) were left byte-untouched (`mtime` all before session start, see `boundary_untouched_checks.json`).

## TDD Red evidence (before implementation existed)

Test files written first (before any `scripts/workflow*.py` existed), later reorganized by splitting files for pure LOC `<250` while keeping all assertions and adding coverage; `tests/test_report_audit.py` untouched.

Actual command `python -m pytest -q` before implementing workflow modules (saved at `references/workflow-evidence/tdd-red-pytest.txt`):
```text
E   ModuleNotFoundError: No module named 'workflow_engine'
E   ModuleNotFoundError: No module named 'workflow_spec'
...
ERROR tests/test_workflow_cli.py
ERROR tests/test_workflow_domains.py
ERROR tests/test_workflow_drift.py
ERROR tests/test_workflow_gates.py
ERROR tests/test_workflow_modes.py
5 errors in 0.60s
EXIT_CODE=2
```
Original 23-test suite run separately at the same moment: `23 passed in 1.06s` (exit 0).

## Mechanical acceptance commands (actual final results)

All recorded mechanical exit codes in `references/workflow-evidence/mechanical_exit_codes.json` are `0` (re-run after F1–F4 fixes):
- `python -m pytest -q` → exit `0`, `60 passed in 28.94s` (original untouched 23 + 30 workflow tests + 7 review-fix regression tests in `tests/test_workflow_review_fixes.py`).
- `python scripts/report_cli.py --help` → exit `0` (`report_cli_help.txt`). Note: first runner script passed `"scripts", "report_cli.py"` as two argv items (runner typo → exit 1); fixed to `scripts/report_cli.py` and re-run for real (final log file records exit 0 with real argparse usage).
- `python scripts/workflow_cli.py --help` → exit `0` (`workflow_cli_help.txt`), listing `{init,resume,status,verify,advance,record,reopen}`.
- `ruff check scripts tests` → exit `0`, `All checks passed!` (`ruff_check.txt`).
- `ruff format --check scripts tests` → exit `0`, `32 files already formatted` (`ruff_format_check.txt`).
- `check-no-excuse-rules.py` on all 32 `.py` files in `scripts/` and `tests/` (includes all changed/new files) → exit `0`, `no violations in 32 file(s)` (`check_no_excuse.txt`).
- Pure LOC (non-blank, non-`#` lines, matching `check-no-excuse-rules.py`) for every production Python file (`pure_loc.txt`): max `workflow_state.py` at `227`, others `56`–`219`; `OVER_LIMIT_COUNT=0`. Original three modules remain `62`/`213`/`70`.
- `SKILL.md` line count: `179` lines (`<250`), 0 stage-ID literals in `SKILL.md` and `README.md` (enforced by `test_docs_do_not_duplicate_stage_table`), all 10 stage IDs mapped in `references/workflow-provenance.md`.

## LSP zero diagnostics — honest channel disclosure and canary proof

This window is a reduced-profile window (LITE notice): built-in `lsp_diagnostics` and LSP MCP are unavailable here. `opencode.jsonc` L30–L35 documents that on this machine the built-in LSP for Python uses **ruff** server, and prior session's `lsp_diagnostics` outputs were `warning[Ruff]`.

Honest correction trail (per 实事求是):
1. An early naive stdio pyright probe in this window initially printed 0 diagnostics — that probe lacked a canary check and was later proven **vacuous** (pyright URI format mismatch `file:///C:/...` vs pyright's `file:///c%3A/...`, plus missing `extraPaths` client setting because `pyproject.toml` declares `extraPaths` under `[tool.basedpyright]`). We discarded that probe rather than cite it as evidence.
2. Replaced by `C:\Users\rog\AppData\Local\Temp\opencode\lsp_dual_verify.py`, which spawns **two real stdio LSP JSON-RPC sessions** — `C:\Users\rog\.local\bin\ruff.exe server` (the exact LSP backend used by OpenCode's built-in Python LSP here) and already-installed `pyright-langserver.js --stdio` (with `python.analysis.extraPaths` = `<skill>/scripts` in client `workspace/configuration`) — and enforces a **canary sensitivity gate**: an in-memory virtual Python file with deliberate errors MUST produce `CANARY diagnostics > 0` or the session is refused as `FAIL`.

Final actual output after F1–F4 fixes (`references/workflow-evidence/lsp_dual.txt`, exit `0`):
```text
[Ruff LSP (ruff server)] CANARY diagnostics=2
[Ruff LSP (ruff server)] LSP_SUMMARY files=32 diagnostics=0 missing_publish=0
[Ruff LSP (ruff server)] VERDICT=PASS
[Pyright LSP (pyright-langserver --stdio)] CANARY diagnostics=2
[Pyright LSP (pyright-langserver --stdio)] LSP_SUMMARY files=32 diagnostics=0 missing_publish=0
[Pyright LSP (pyright-langserver --stdio)] VERDICT=PASS
DUAL_LSP_RESULT ruff_ok=True pyright_ok=True
```
The pyright pass caught two real `doc: Document` factory-as-type annotations in `workflow_fixtures.py`; fixed with `DocType` (`docx.document.Document`) alias. After adding `tests/test_workflow_review_fixes.py`, both canary-gated LSP sessions were re-run over all 32 files with 0 diagnostics. (Editor write-hook inline diagnostics shown transiently in this LITE window are from a client without `extraPaths` for `scripts/`; the standalone canary-verified LSP sessions pass `extraPaths=[<skill>/scripts]` and report `missing_publish=0`, `diagnostics=0`.)

## Experiment-one regression audits (read-only, v21 untouched)

Both exit `0` using `examples/audit-config.example.json`:
- Markdown `实验一报告_v21_终稿.md`: `WARN SUMMARY_DIGITS_REVIEW` only, `METRICS: ReportMetrics(total_cjk=1936, summary_cjk=440, summary_paragraphs=3, figures=36)` (`exp1_v21_md_audit.txt`).
- DOCX `实验一实习报告.docx`: `WARN SUMMARY_DIGITS_REVIEW` only, `METRICS: ReportMetrics(total_cjk=2032, summary_cjk=440, summary_paragraphs=3, figures=37)` (`exp1_v21_docx_audit.txt`).

`audit_config.py`, `report_audit.py` and `report_cli.py` mtimes are all before session start (`2026-12-24T04:40`–`04:49Z`, session started `2026-12-24T08:13:57Z`), proving they were not written during this upgrade. All 6 existing real reports (experiment-one v21 `.docx` and `.md`, experiments 2–5 `.docx`) have identical SHA-256, size and `mtime_ns` before and after all test/demo runs (`boundary_untouched_checks.json`: `all_existing_reports_untouched: true`). No ENVI skill directory was created.

## Three-domain generality demonstration

`references/workflow-evidence/three_domain_demo.txt` records three synthetic templates and reports built in a fresh temp directory with deliberately different structure, software, style, summary rules, TOC and deliverables, all driven from intake to final delivery:

| Profile | Domain & software | Headings (style) | Summary rule | TOC / delivery count | Result |
|---|---|---|---|---|---|
| rs | 遥感影像定量反演 / RSBench | 5 custom headings (`Heading 2`) | `总结与体会`, 2 paragraphs, `[70, 280]` CJK, digit warning adjudicated, `check_figure_numbers=False` | static / 1 deliverable | `PASS`, `verify` issues = 0 |
| gis | GIS空间分析地理实训 / GeoKit Desktop | 4 custom headings (`Heading 1`) | `实训心得`, 4 paragraphs, `[60, 320]` CJK, custom filename regex | field / 2 deliverables (report + PDF map) | `PASS`, `verify` issues = 0 |
| survey | 工程测量野外实习 / AdjustPro 等 | 3 custom headings (`Heading 3`) | `实习总结`, 3 paragraphs, `[90, 420]` CJK, min numbered paragraphs 2 | static / 1 deliverable | `PASS`, `verify` issues = 0 |

Additional tests verify: profile omitting headings/summary fields inherits machine-measured template values; no-template run uses legacy defaults but forces `layout_pending_confirmation=True` and delivers `CONDITIONAL` containing `版式/篇幅待用户确认`; MERGE rejects unaccepted sources at init, blocks tampered sources during `advance`, requires `toc_recalc` at page verification and allows `n/a` of DOCX audit with reason+evidence.

## Real temp-directory end-to-end demonstration (post-F1–F4 fix final code)

> Superseded earlier pre-fix run `run_1798105045` (which ran before artifact-hash locking and against the pre-fix `workflow.v1.json` sha256) and replaced on disk with fresh logs from `C:\Users\rog\AppData\Local\Temp\opencode\geo_wf_e2e_final_live\run_1798107202` on the final code and final spec.

Real subprocess calls of `workflow_cli.py` in a fresh temp directory (`C:\Users\rog\AppData\Local\Temp\opencode\geo_wf_e2e_final_live\run_1798107202`), domain RS water-body inversion (`DOMAIN_CASES[0]` rs: 5 headings, `总结与体会` 2 paragraphs, static TOC, software `RSBench`):
1. `e2e_demo_part1.txt`:
   - `init --mode DRAFT` exited `0` while target report `水体反演报告.docx` **did not yet exist** (`report_exists_before=False`).
   - `resume` printed 134-char receipt with all five required elements (`当前阶段 / 漂移 / 下一步唯一动作 / 禁越闸门 / 必需产物`).
   - Deliberate skip `advance --stage DELIVERED` exited `1` (`STAGE_ORDER_VIOLATION`); current stage stayed `INTAKE_CONTRACT`.
   - Real CLI advances stages 1–6 exited `0` while report `.docx` not yet built; `SUMMARY_FROZEN` first proved fail-closed in an earlier script attempt (`REPORT_MISSING`, exit 1 when report absent at freeze); after building report, `SUMMARY_FROZEN` `advance` exited `0`.
   - New F1 live proof via CLI: appended trailing space to stage-2 `evidence_ledger.json` (JSON still valid, sha256 changed) → CLI `verify` exited `1` (`passed EVIDENCE_LEDGER artifact sha256 mismatch (tampered): evidence_ledger`) and CLI `advance` exited `1` (`PAST_ARTIFACT_INVALID`); restoring exact original bytes made CLI `verify` exit `0` (`VERIFY_OK`).
2. `e2e_demo_part2.txt`:
   - Appended a paragraph to frozen report `.docx` → `resume` exited `0` with `漂移: 是(FROZEN_REPORT_CHANGED)`; `advance` exited `1` (`DRIFT_FROZEN`); `verify` exited `1`.
   - Two fresh-process `resume` calls produced byte-identical stdout (`TWO_FRESH_RESUME_IDENTICAL=True`).
   - Explicit `reopen --stage SUMMARY_FROZEN --reason ...` exited `0` (`frozen_cleared=True`) → rebuilt clean report → re-advanced `SUMMARY_FROZEN` and `DOCX_AUDIT` via real CLI (both exit `0`).
   - Rendered pages via real `officecli view ... screenshot --page N -o ...`: page 1 exited `0` (159,330 B PNG), page 2 exited `1` with no PNG → actual page count = 1 (explicit page probes, not self-reported total).
   - Main agent ran real `look_at` tool on `page-1.png`. Actual observation: 5 headings (`一、研究目标`..`五、总结与体会`) visible; top cover line `封面 课程名称 班级 日期` present with placeholder text; **no static TOC entries/page numbers visible on page 1**; 1 solid red/orange square image visible without caption; summary is last heading with 2 paragraphs and final sentence fully visible with nothing after it.
3. `e2e_demo_part3_finish.txt` and `e2e_demo_delivery_manifest.json`:
   - Wrote those **actual `look_at` observations verbatim** into `render_evidence.json` (`inspected: true` only after real `look_at` inspection).
   - Recorded the two real `look_at` gaps (static TOC not visible in render; cover placeholder & missing image caption) via real CLI `record --unverified-claim` (both exit `0`).
   - Stage 9 `advance` exited `0`; stage 10 `DELIVERED` `advance` exited `0` with `verdict=CONDITIONAL` — **not** inflated to PASS, because `unverified_final_claims` were genuinely present. Manifest `verdict` = `CONDITIONAL` and `unresolved_items` contains exactly those 2 recorded claims.
   - Post-delivery `verify` exited `0` (`VERIFY_OK`, machine integrity passes on `CONDITIONAL` delivery per documented contract); post-delivery `resume` exited `0` with `已完成(10/10)`, `漂移: 无`, 122 chars (`<=400`).
   - Human-evidence files in this E2E (`word_pagination`, `user_acceptance`) are explicitly labeled `DEMO-STAND-IN 演示占位（非真实用户确认）` external files to exercise file+hash reference only; state commands never create or edit them. Real reports require genuine user evidence files.

## Pre-edit skill-evaluator baseline and independent review (cross-family)

- Pre-edit read-only `skill-evaluator` via GLM-5.4 direct API channel (producer `kimi-coding/k3.2-flash`, reviewer `glm-5.4` — different model family): **90/100**, edit allowed = yes (`references/skill-evaluator-before-workflow-20261224.md`).
- Post-upgrade Round-1 independent read-only review (`references/workflow-independent-review-20261224.md`, GLM-5.4 HTTP 200, `finish=stop`): verdict `CONDITIONAL` (no CRITICAL; 1 MAJOR = F1 unverified artifact hashes, 3 MINOR = F2 render `role` KeyError, F3 dead `--user-wording`, F4 resume `next_action` wrong for MERGE source drift). Two earlier oversized-packet calls failed (32k token budget eaten by reasoning → `finish=length` empty content; 65k budget timed out at 560s) — switched to compact 180,915-char packet which completed normally (`in_tokens=45572 out_tokens=23102`).
- All F1–F4 findings were fixed with TDD red (`tdd-red-review-fixes.txt`: 6 failed first, including confirmed `KeyError: 'role'`) then green (60 passed), covered in `decisions.md` entry #6 (which also explicitly corrects entry #5's early naive LSP probe phrase).
- Round-2 re-review covering F1–F4 fixes and all first-round unreviewed files is recorded in `references/workflow-independent-rereview-20261224.md`; verbatim verdict and summary appended below.

### Round-2 independent cross-family re-review result (2026-12-24)

Runner result line (verbatim):
`REVIEW_OK provider=glm-5.4 http=200 finish=stop in_tokens=74063 out_tokens=17048 elapsed_s=206.3 chars=8741`

Verbatim verdict and closing lines from `references/workflow-independent-rereview-20261224.md`:
> `## 1. Verdict`
> `` `PASS`。F1–F4 均已在代码层闭环且有先红后绿回归测试与真实 CLI E2E 佐证；首轮未审文件（README/provenance、CLI/三域/修复测试与 fixtures、layout/docx 脚本、原审计三件套、decisions 尾部、E2E 证据）逐一复核未见阻塞缺陷或测试放水；非协商项全部成立（原 23 测未动、审计语义不变、命令不改报告体、人证不自动伪造、无 exp1 硬编码、文档不复制阶段表、无 `|| true`/跳过测试）。剩余项均为非阻塞建议与设计边界说明。 ``

- F1–F4: all four marked `已闭环` by reviewer with file/function/test citations (`test_f1a/f1b/f1c/f1d`, `test_f2`, `test_f3`, `test_f4`).
- Requirement coverage table (rows 1–9): all 9 marked `已落实`. Note reviewer explicitly annotated row 9 parenthetically that KB/STATE pointers and `verify_task`/`archive_gate` are session-closure steps outside the static packet ("KB/STATE 指针与 verify_task/archive_gate 属会话收尾，包内无反证"). Their real outputs are recorded below after execution.
- Section 5 explicit conclusion (verbatim): `**无阻塞问题。**` Reviewer listed 3 optional non-blocking suggestions only (checking manifest on `blocked` DELIVERED status, preflight check of stage evidence hashes, and re-running `audit_document` at DELIVERED as defense beyond workflow.json root of trust). Per minimal-fix discipline and reviewer `PASS`, non-blocking optional suggestions were not chased further after verification passed.
- Section 6 lists 43 reviewed absolute paths verbatim in the report file (all skill scripts, tests, SKILL.md, README.md, decisions.md, provenance, evidence logs).

### Session-closure gates (archive_gate & verify_task)

Executed after KB/STATE pointer updates and all file edits were finished (T1 clock order respected). Actual stdout and exit codes saved under `references/workflow-evidence/`:
- `archive_gate_outputs.txt` (`archive_gate start` -> `sync` -> `mark` -> `verify`)
- `verify_task_output.txt` (`verify_task --all --paths ... --review ...`)
