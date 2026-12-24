# Merge and Handoff

Use this only after the individual reports have passed their own evidence and artifact checks.

> Workflow integration: MERGE mode rules and mandatory stages are defined only in `references/workflow.v1.json`. `workflow_cli.py init --mode MERGE --source-report <a.docx> --source-report <b.docx> ...` refuses at init unless each source has either a sibling `.geo-report/workflow.json` with final delivery `passed` and matching frozen report hash, or an explicit `profile.merge_items` entry with matching `sha256` and `accepted`/`frozen` true. Source hashes are re-checked on every `advance`. Merged delivery requires `render_evidence` and a `toc_recalc` JSON artifact (`{"recalculated": true, "pages": [...]}`) after static TOC pages are recomputed.

## Preconditions

- Every required experiment/subtopic has a final report.
- Each report's user wording and final screenshots are frozen.
- File names contain no student name.
- Class/cover wording has been reviewed. Do not silently normalize different existing reports without asking the user.
- The expected report count is computed from the actual assignment, not remembered from a previous project.

## Merge sequence

1. Inventory the individual DOCX files and their source evidence.
2. Choose the required cover and section order from the teacher's instruction.
3. Merge without silently rewriting accepted prose.
4. Recalculate every static TOC after the combined pagination is known.
5. Render the combined cover, TOC, each report boundary, representative figure pages and the last page.
6. Ask the user to verify actual Word pagination before final delivery.

A TOC inherited from an individual report is only a historical value. Never carry `3/3/4/23` or any other page sequence into a new report or merged document.

## Combined-document checks

- Required number of reports is present once each.
- Covers, headings and summary sections are not dropped at report boundaries.
- Images remain aligned and no empty caption paragraphs are introduced.
- Section/page references point to the combined document, not the old standalone files.
- Final filename contains no student name.

## Handoff package

Record a compact manifest containing:

- final DOCX and optional PDF paths;
- source drafts and evidence ledgers;
- audit commands and actual exit outcomes;
- rendering directory and pages inspected;
- unresolved user actions, especially Word pagination;
- next deferred task, if any.

Update the project STATE with artifact links and verification status. Do not paste the full evidence ledger or every review into the long-term memory; store pointers to the real files.

## Future ENVI skill

The reusable inheritance is the evidence gate, input/output verification, anomaly/alternative classification, regression testing, user-final wording freeze and retrospective method. ENVI software paths, parameter conditions and operating exceptions must be derived from the actual six experiments later; this report skill does not certify them.
