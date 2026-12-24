# Evidence and Content Control

Use this reference before drafting. Its purpose is to make every material claim traceable without turning the report into a database dump.

> Workflow integration: evidence ledger JSON and the commitment (`promises`) list are machine-checked artifacts defined in `references/workflow.v1.json` (sole stage table) and recorded through `scripts/workflow_cli.py` (`--artifact evidence_ledger=<path>` and `--evidence <source_file>`). Stage `n/a` never waives attached reason and evidence requirements.

## Evidence ledger

Create one row per operation, result or limitation that may enter the report.

| Field | Meaning |
|---|---|
| `claim_id` | Stable local identifier, not a figure number |
| `operation` | What the student actually did |
| `input` | Source dataset, vector, table, model or previous output |
| `output` | Raster, table, equation, map, screenshot or observed behavior |
| `source_path` | Real file, screenshot, log or user-supplied record |
| `status` | VERIFIED / INFERRED / UNKNOWN / USER_WORDING |
| `report_location` | Objective, body step, validation, map analysis or summary |
| `disposition` | Keep, verify, omit or ask the user |

Do not paste the entire ledger into the student report. It is an audit tool.

## Status rules

- **VERIFIED**: directly supported by an original artifact or a reproducible calculation. Record the artifact and, for derived numbers, the recomputation command.
- **INFERRED**: a reasoned interpretation whose basis and limits can be stated. Do not present it as measured fact.
- **UNKNOWN**: missing, conflicting or unchecked. Verify, omit or ask; never fill the gap with a plausible cause.
- **USER_WORDING**: final text supplied by the user. Preserve verbatim; it is not a license to invent supporting data elsewhere.

A historical STATE entry is a locator, not proof by itself. Reopen the referenced file when the claim affects results.

## Objective commitment matrix

Translate the teacher's objectives into observable deliverables before writing:

| Promise | Evidence required | Body location | Status |
|---|---|---|---|
| Data understanding | Sensor/data description tied to the actual input | Opening or preprocessing | pending |
| Processing completion | Intermediate outputs and representative screenshots | Process steps | pending |
| Model/result | Equation, classification, index or detected object | Result step | pending |
| Validation | Independent points, metrics, comparison or error analysis | Validation | pending |
| Spatial/statistical analysis | Actual distribution, area, count or class pattern | Analysis | pending |
| Map product | Required title, legend, scale, north arrow and export | Cartography | pending |

A body that merely says “processing completed” does not discharge a validation or analysis promise.

## Numeric claims

For each number, record whether it is:

1. read directly from software;
2. recomputed from an output raster/table;
3. copied from a teacher reference;
4. interpreted from a chart.

Do not mix these provenance types. If a historical value is contradicted by a fresh computation, preserve the correction note and identify which field or artifact caused the earlier mistake.

## Method-relevant anomalies

Retain an anomaly when it changes the method, explains a correction or limits interpretation. Compress it to observation, verified cause or unknown cause, and consequence. Do not narrate every retry.

Examples include incompatible storage order, background values entering a ratio, an unavailable plotting tool replaced by an equivalent verified method, or a reference discrepancy traced to an upstream output.

## Uncertainty versus significance

The prohibition on unsupported claims targets mechanisms, numbers, coverage and limitations. It does not prohibit a macro-level statement about what the student learned or why the workflow matters. A justified sentence about future study is not treated as an unsupported experimental fact.

## Evidence gaps

When material is missing, continue with structure and clearly list the gap. Do not create a plausible screenshot, parameter, sampling date, experiment step or reference. Final verdict remains CONDITIONAL or BLOCKED for claims depending on that gap.
