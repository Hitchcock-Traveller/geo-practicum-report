<!-- Independent read-only review | provider=glm-5.4 http=200 finish=stop in_tokens=24138 out_tokens=7662 elapsed_s=93.7 chars=4676 | prompt=C:\Users\rog\AppData\Local\Temp\opencode\geo_workflow_upgrade_20261224\pre_edit_eval_prompt.txt -->

## Skill Scorecard: geo-practicum-report

**Source path**: `C:\Users\rog\.config\opencode\skills\geo-practicum-report`
**Scored at**: 2026-12-24 (packet-dated; read-only session, wall-clock unavailable)

> Evaluation basis: static read of the full supplied packet (SKILL.md, decisions.md, all references, 3 script modules, tests, example config). No files modified, no commands rerun; runtime claims cross-checked statically against `verification-log.md` and the two archived independent reviews.

### Per-Dimension Scores

| # | Dimension | Score (1-10) | Issue |
|---|---|---|---|
| 1 | Trigger quality | 9 | 10 quoted Chinese triggers + 3 sideways entries + 4 exclusions, but no English phrasings ("write my GIS lab report") and only ENVI/QGIS/CASS named (no ArcGIS/Erdas/drone triggers) |
| 2 | Defaults coverage | 8 | 9-parameter table covers every step fork, but no rationale column; output-language default and audit thresholds live outside the table (example config not pointed to) |
| 3 | Step architecture | 9 | 8 steps, explicit exit gates on 1–7 with FINALIZE/MERGE skip path; gates are prose not pass/fail checkboxes, Step 8 terminal by design |
| 4 | Reference strategy | 9 | 174-line SKILL.md with 6 load-bearing references; minor duplication between Step 4/5 keep-compress lists and `style-and-layout.md`; 2 archived eval reports stored in references/ |
| 5 | Dynamic content | 9 | Probe → 4-branch decision tree → multiple method paths with honest incomplete-labeling; no probe for image-inspection capability before "read the saved image" |
| 6 | Output template | 9 | 6 numbered sections + PASS/CONDITIONAL/BLOCKED verdict enum + anti-scope-creep next action; internal format of sections 3–5 unspecified |
| 7 | Error handling | 9 | 11-row troubleshooting table, 2-retry stop, frozen-artifact rule, exit 0/1/2 taxonomy now code-consistent incl. N1 fix; malformed-XML-in-valid-ZIP DOCX remains a documented loud failure |
| 8 | Code/formula quality | 9 | Frozen Pydantic config, lazy import, narrow `PackageNotFoundError`/`BadZipFile` catch, 23-test suite; `FIGURE_PATTERN` can hard-false-positive on noun compounds like "专题地图2幅"; `inline_shapes` misses floating-anchored images (metrics only) |
| 9 | Conciseness | 10 | OK — 174 lines (< 200) with comprehensive references |
| 10 | Domain accuracy | 9 | Four-section Chinese practicum conventions, static-TOC recalc, Word-pagination verification, honest ENVI-skill deferral; no factual errors found |

**Overall**: 90/100 — exceptional / production (top band per rubric; ship as-is, template-grade)

### Structural Metrics

- SKILL.md lines: 174 (consistent with verification-log.md and prior independent counts)
- Triggers in description: 10 quoted comma-separated + 3 paraphrased sideways entries (plus 4 explicit exclusions)
- Numbered steps: 8 (`## Step N`; exit gates on Steps 1–7, Step 8 = terminal output contract)
- Reference files: 6 load-bearing `.md` listed in SKILL.md (8 total in references/ incl. 2 archived evaluation reports); plus 3 scripts, 1 test module, 1 example config
- decisions.md present: yes (entries: 4, append-only 4-tuple format with diagnosis/candidates/evidence/result/source)

### Top 3 Improvements (impact-ranked)

1. [Highest] Add a rationale column to the Defaults table plus a pointer row to `examples/audit-config.example.json` for audit-threshold defaults, and state the output-language default explicitly (lifts the weakest dimension, #2).
2. [High] Extend the description with English trigger phrasings ("write my GIS lab report", "review my remote sensing practicum report") and adjacent software/workflow names (ArcGIS, Erdas, eCognition, 无人机倾斜摄影) so those requests still route here.
3. [Medium] Tighten `FIGURE_PATTERN` with a negative lookbehind (e.g. `(?<!地)图\s*\d+`) to prevent hard FIGURE_NUMBER false positives on noun compounds like “专题地图2幅”, with a failing-test-first regression; optionally add a Step-1 probe/fallback for image-inspection capability.

### Decision Required

This skill can be edited WITHOUT exceeding quality regression risk: **yes**
If yes, recommended edits: limited to the three polish items above (docs/description + one regex tightening with regression test).
Precautions: write the failing test before touching `FIGURE_PATTERN`; do not modify `USER_WORDING` freeze handling, anti-overfitting prohibitions, default flag values, or exit-code semantics; after any edit rerun `python -m pytest -q`, Ruff/format, and both v21 audits expecting exit 0 with only `SUMMARY_DIGITS_REVIEW`; append the outcome to `decisions.md`.

*Exit-gate check: 10 dimension rows ✓, overall ✓, structural metrics ✓, top-3 improvements ✓, decision block ✓.*
