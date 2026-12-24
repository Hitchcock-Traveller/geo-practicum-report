# Troubleshooting

Use the smallest fix that addresses the demonstrated cause. Do not repeat an unchanged failing command and call it a new attempt.

| Symptom | Likely cause | Bounded recovery |
|---|---|---|
| Summary exists in Markdown but disappears in DOCX | Builder-specific heading/blank-line parsing | Restore the required blank lines, rebuild, then inspect the DOCX for heading, three paragraphs and final sentence |
| Renderer says the report is shorter than expected | Renderer omitted the final page | Render explicit pages and inspect the last page; use Word for final pagination |
| Static TOC is one page behind | Page count was copied before the last-page check | Recompute from actual rendered/Word pages and regenerate the static TOC |
| Audit passes but user rejects the report | Style/coverage judgment is outside the scanner | Compare against the template and user intent; do not add more scanner rules to force agreement |
| Summary is short and flat | Caution was overextended into deleting significance | Restore whole-task, capability and transferable-method progression; keep result details out |
| Summary contains many digits | Could be a result dump or merely names such as HJ-1B | Read the sentences; warning alone is not an error |
| External models disagree | They are using different style assumptions | Separate evidence issues from taste; verify facts and let the user decide style |
| Revision removed too much | Review optimized for deletion rather than completeness | Recheck objective commitments, figure lead-ins, anomalies and summary significance |
| A limitation cannot be fully checked | Evidence inventory is incomplete | State the scope actually checked, omit the broader claim or ask the user |
| DOCX audit unavailable | `python-docx` is missing or the file is invalid | Use the declared dependency/valid DOCX; otherwise continue Markdown review and require Word/PDF visual inspection |
| CLI returns 2 | Input path, encoding or JSON config is invalid | Correct the named input; do not treat it as a report-style failure |
| `STATE_CORRUPT` / `STATE_MISSING` / `REPORT_DIR_MISSING` | State file hand-edited, deleted or wrong `--report-dir` | Do not fabricate stage progress by hand-writing `workflow.json`; recover from a real run or re-initialize a separate task directory |
| `WORKFLOW_VERSION_MISMATCH` / `WORKFLOW_HASH_MISMATCH` | State was created under a different `workflow.v1.json` version or bytes | Never patch `workflow_sha256` in state to bypass; for a new task init fresh state under current spec; for an active task ask user before migrating |
| `STAGE_ORDER_VIOLATION` or `STAGE_ORDER_INTEGRITY` | Trying to advance a stage other than `current_stage`, or state shows a later stage finished before an earlier one | Run `resume` and `status`; advance only the reported current stage; reopen explicitly if intentionally redoing earlier work |
| `TEMPLATE_ROLLBACK` / template drift in `resume` | Teacher template file changed on disk after baseline | Expected anti-drift behavior: let state roll back to template baseline, re-measure the new template and rebuild affected stages |
| `DRIFT_FROZEN` (advance/verify non-zero; resume shows drift) | Report, summary section or frozen user text file changed after summary freeze | Diff against the frozen artifact; if user approved revision, run `reopen` on summary freeze stage or earlier with `--reason` and refreeze. Reopening only audit/render stages will NOT clear freeze |
| `n/a` refused (`NA_NOT_ALLOWED`, `NA_REASON_REQUIRED`, `NA_EVIDENCE_REQUIRED`, `NA_FREEZE_REQUIRED`) | Mode disallows `n/a`, reason/evidence missing, or FINALIZE lacks frozen hash/prior acceptance evidence | Execute the stage normally or supply non-empty `--reason`, existing `--evidence` files and (FINALIZE) `--acceptance` evidence at init |

## Stop conditions

Stop and report after two retries with no new information. Preserve the last working artifact and show the real error output. Do not weaken a test, delete a failing case or declare success solely because a different check passed.

## Frozen artifacts

Never rewrite a user-final summary to resolve a scanner warning. Fix the scanner's interpretation or document the reviewed warning instead.
