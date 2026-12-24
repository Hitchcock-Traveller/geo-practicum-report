# Style and Layout Contract

This file separates the user's explicit decisions from measurements and assistant suggestions. A current teacher template or a new user decision overrides the defaults.

> Workflow integration: per-report profile fields (`examples/workflow-profile.example.json`) and template baseline measurements drive the fixed state machine (`references/workflow.v1.json`). Once summary wording is frozen, `workflow_cli.py` records summary, user text file and report hashes and blocks `advance` on later changes until explicitly reopened. Reopening later stages never clears summary freeze.

## Default user decisions

- Write the student's interaction with the software and data; AI, assistants and drafting scripts do not appear in the student report.
- Follow the teacher template rather than displaying every operational detail.
- Do not include unverified mechanisms, numbers or limitations.
- Write the final summary from a macro perspective, without result-number dumps or retry details.
- Use natural transitions; do not insert particles or connectors mechanically.
- Do not narrate repetitive rework. Preserve method-relevant corrections in concise form.
- Preserve user-supplied final wording exactly.
- Do not place the student's name in the filename.
- By default avoid arrows, corner brackets, dashes and numbered figure captions.

These are defaults for this user's reports, not a claim that every teacher or institution shares them.

## Measure the current template

Record the following for each new report:

| Item | What to record |
|---|---|
| Cover | Topic, class wording, date and required fields |
| Headings | Section names, Word styles and automatic numbering |
| Lists | Numbering IDs or visible format and indentation |
| Body | Font, point size, line spacing and first-line indent |
| Figures | Width, alignment, lead-in style and whether captions exist |
| Section 3 | CJK length, paragraph count and longest paragraph as descriptive data |
| Summary | Paragraph count, CJK length and progression of meaning |
| TOC | Static or field-based, entry count and actual Word page numbers |

Measurements describe the current target; they do not become universal limits.

## Body density

Use the test “needed to satisfy the objective or understand the method”, not “true, therefore included”.

- Screenshots already showing parameters normally need a concise lead-in, not a repeated parameter table.
- Results and validation need enough numbers to be checkable.
- An alternative method belongs when it demonstrates an equivalent verified route, not when it merely explains frustration.
- Do not force all sentences to be short. Vary length according to the idea.
- Template-style label openers are allowed. Do not impose a quota on “如图所示” or on two-character paragraph openings.

## Summary progression

The default three paragraphs answer different questions:

1. **Whole-task understanding**: what was accomplished and what the data/workflow now means.
2. **Capability and connections**: what can be done and how upstream choices affect downstream results.
3. **Transferable method and significance**: why the learned workflow matters beyond this single experiment.

Avoid result-number repetition, software troubleshooting and generic praise. Also avoid the opposite failure: a flat summary that merely compresses the process and never states its significance.

A summary may contain a satellite or software name with digits. A numeric warning asks for review; it does not automatically prove that result numbers are being dumped.

## Prohibited overfitting

Do not turn these historical assistant heuristics into hard pass/fail rules:

- a fixed `1.45x` or `1.2x` template-length ceiling;
- a universal longest-paragraph threshold;
- a sentence-length standard-deviation target;
- a fixed frequency for repeated openings or figure lead-ins;
- experiment-one's 23 pages, 36 figures, `414±50` summary or `3/3/4/23` TOC.

If a project genuinely needs such a threshold, record its source and obtain the user's approval before adding it to the audit config.

## Frozen user wording

Once the user writes or approves the final sentence/paragraph, perform presence, factual and layout checks only. Do not “improve” it, normalize spaces, replace synonyms or send it to another reviewer for rewriting.
