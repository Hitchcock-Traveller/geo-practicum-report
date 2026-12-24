"""Machine gate handlers for body, ledger, baseline and density stages."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from workflow_docx import measure_template, read_full_text
from workflow_gates_intake import (
    INTAKE_CHECKS,
    nonempty_str,
    nonempty_str_list,
)
from workflow_spec import (
    EVIDENCE_STATUSES,
    CheckContext,
    JsonValue,
    cjk_count,
    fail,
    load_json_file,
    norm_heading,
    norm_ws,
    stage_id_for_check,
)


def _ledger_item_valid(item: JsonValue) -> None:
    if not isinstance(item, dict):
        fail("LEDGER_ITEM_INVALID", "ledger item must be an object", 1)
    if not all(nonempty_str(item.get(k)) for k in ("id", "statement", "source")):
        fail("LEDGER_ITEM_FIELDS", "ledger item needs id, statement and source", 1)
    status = item.get("status")
    if status not in EVIDENCE_STATUSES:
        fail("LEDGER_STATUS_INVALID", f"ledger status invalid: {status}", 1)
    if status == "UNKNOWN" and not nonempty_str(item.get("disposition")):
        fail("LEDGER_UNKNOWN_DISPOSITION", "UNKNOWN ledger items need disposition", 1)


def ledger_valid(ctx: CheckContext) -> None:
    """Validate evidence ledger items, statuses and promise list."""
    art = ctx.state["stages"][ctx.sid]["artifacts"]["evidence_ledger"]
    data = load_json_file(Path(art["path"]), "LEDGER_INVALID")
    _validate_ledger_data(data)


def _validate_ledger_data(data: dict[str, Any]) -> None:
    items = data.get("items")
    if not isinstance(items, list) or not items:
        fail("LEDGER_ITEMS_EMPTY", "evidence_ledger.items must be non-empty", 1)
    for item in items:
        _ledger_item_valid(item)
    promises = data.get("promises")
    if not isinstance(promises, list) or not promises:
        fail("LEDGER_PROMISES_EMPTY", "evidence_ledger.promises must be non-empty", 1)
    for pr in promises:
        if (
            not isinstance(pr, dict)
            or not nonempty_str(pr.get("id"))
            or not nonempty_str(pr.get("text"))
        ):
            fail(
                "LEDGER_PROMISE_INVALID", "each promise needs non-empty id and text", 1
            )


def _no_template_baseline(
    ctx: CheckContext, bj: dict[str, Any], sp: int, sh: str, toc_mode: str
) -> None:
    state = ctx.state
    if bj.get("no_template") is not True or not state["profile"].get(
        "layout_pending_confirmation"
    ):
        fail("NO_TEMPLATE_FLAG_REQUIRED", "no-template baseline must mark pending", 1)
    heads = bj.get("headings")
    if not nonempty_str_list(heads):
        fail("BASELINE_HEADINGS_INVALID", "baseline headings must be strings", 1)
    m = measure_template(None, state["profile"])
    state["baseline"] = {
        **m,
        "headings": [norm_heading(str(h)) for h in heads],
        "summary_heading": norm_heading(sh),
        "summary_paragraphs": sp,
        "toc_mode": toc_mode,
    }


def template_baseline_valid(ctx: CheckContext) -> None:
    """Verify template baseline matches real machine measurement of template."""
    state, sid = ctx.state, ctx.sid
    bj = load_json_file(
        Path(state["stages"][sid]["artifacts"]["template_baseline"]["path"]),
        "BASELINE_INVALID",
    )
    toc_mode, sp, sh = (
        bj.get("toc_mode"),
        bj.get("summary_paragraphs"),
        bj.get("summary_heading"),
    )
    if (
        toc_mode not in ("static", "field")
        or not isinstance(bj.get("layout"), dict)
        or not bj["layout"]
    ):
        fail("BASELINE_FIELDS_INVALID", "toc_mode and non-empty layout are required", 1)
    if (
        not isinstance(sp, int)
        or isinstance(sp, bool)
        or sp < 1
        or not nonempty_str(sh)
    ):
        fail(
            "BASELINE_SUMMARY_INVALID",
            "summary_paragraphs>=1 and summary_heading required",
            1,
        )
    sh_s, toc_s = str(sh), str(toc_mode)
    tpl = state.get("template_path")
    if not tpl:
        _no_template_baseline(ctx, bj, sp, sh_s, toc_s)
        return
    if bj.get("template_sha256") != state["template_sha256"]:
        fail("BASELINE_TEMPLATE_HASH_MISMATCH", "baseline template_sha256 is stale", 1)
    m = measure_template(Path(tpl), {**state["profile"], "summary_heading": sh_s})
    if bj.get("headings") != m["headings"] or sp != m["summary_paragraphs"]:
        fail(
            "BASELINE_MEASUREMENT_MISMATCH",
            "baseline differs from template measurement",
            1,
        )
    if toc_s == "field" and not m["has_toc_field"]:
        fail(
            "BASELINE_TOC_MODE_MISMATCH",
            "baseline declares field TOC but template lacks it",
            1,
        )
    state["baseline"] = {
        **m,
        "summary_heading": norm_heading(sh_s),
        "summary_paragraphs": sp,
        "toc_mode": toc_s,
    }


def promises_fulfilled(ctx: CheckContext) -> None:
    """Verify every commitment promise is fulfilled and keywords appear in body."""
    l_art = ctx.state["stages"][stage_id_for_check(ctx.defn, "ledger_valid")][
        "artifacts"
    ].get("evidence_ledger")
    if not l_art or not Path(l_art["path"]).is_file():
        fail("LEDGER_ARTIFACT_MISSING", "evidence ledger artifact unavailable", 1)
    base_ledger = load_json_file(Path(l_art["path"]), "LEDGER_INVALID")
    _validate_ledger_data(base_ledger)
    stage_arts = ctx.state["stages"][ctx.sid]["artifacts"]
    ledger = base_ledger
    if "ledger_fulfillment" in stage_arts:
        ledger = load_json_file(
            Path(stage_arts["ledger_fulfillment"]["path"]), "LEDGER_INVALID"
        )
        _validate_ledger_data(ledger)
    base_map = {pr["id"]: pr["text"] for pr in base_ledger["promises"]}
    got_map = {pr["id"]: pr["text"] for pr in ledger["promises"]}
    if got_map != base_map:
        fail(
            "PROMISE_SET_MISMATCH",
            "fulfillment must keep exact stage-2 promise ids and text",
            1,
        )
    body_texts = [
        read_full_text(Path(stage_arts[k]["path"]))
        for k in ctx.required_outputs
        if k != "revision_notes" and k in stage_arts
    ]
    if not body_texts:
        fail("BODY_OUTPUT_MISSING", "no body text artifact for coverage check", 1)
    norm_body = norm_ws("\n".join(body_texts))
    for pr in ledger["promises"]:
        if pr.get("status") != "fulfilled" or not nonempty_str(
            pr.get("report_location")
        ):
            fail("PROMISE_NOT_FULFILLED", f"promise not fulfilled: {pr.get('id')}", 1)
        kw = pr.get("keyword")
        if nonempty_str(kw) and norm_ws(kw) not in norm_body:
            fail("PROMISE_KEYWORD_MISSING", f"promise keyword missing: {kw}", 1)
    rn = stage_arts.get("revision_notes")
    if rn and not read_full_text(Path(rn["path"])).strip():
        fail("REVISION_NOTES_EMPTY", "review revision_notes must not be empty", 1)


def density_review_valid(ctx: CheckContext) -> None:
    """Validate density/fact revision JSON flags and unresolved sourceless list."""
    art = ctx.state["stages"][ctx.sid]["artifacts"]["density_review"]
    dj = load_json_file(Path(art["path"]), "DENSITY_INVALID")
    if dj.get("reviewed") is not True or dj.get("fabricated_success") is not False:
        fail(
            "DENSITY_FLAGS_INVALID",
            "reviewed=true and fabricated_success=false required",
            1,
        )
    keys = (
        "removed_sourceless",
        "removed_rework_or_screenshot_redundancy",
        "retained_method_anomalies",
    )
    if any(not isinstance(dj.get(k), list) for k in keys):
        fail("DENSITY_LISTS_INVALID", "density review list fields missing", 1)
    if dj.get("unresolved_sourceless") != []:
        fail("UNRESOLVED_SOURCELESS", "unresolved_sourceless must be empty list", 1)


def length_bounds_valid(ctx: CheckContext) -> None:
    """Check optional profile min_total_cjk and max_total_cjk on revised body."""
    art = ctx.state["stages"][ctx.sid]["artifacts"].get("revised_body")
    if not art:
        fail("MISSING_ARTIFACT", "revised_body artifact missing", 1)
    n = cjk_count(read_full_text(Path(art["path"])))
    mn, mx = (
        ctx.state["profile"].get("min_total_cjk"),
        ctx.state["profile"].get("max_total_cjk"),
    )
    if mn is not None and n < mn:
        fail("BODY_LENGTH_TOO_SHORT", f"body CJK {n} below {mn}", 1)
    if mx is not None and n > mx:
        fail("BODY_LENGTH_TOO_LONG", f"body CJK {n} above {mx}", 1)


BODY_CHECKS = {
    **INTAKE_CHECKS,
    "ledger_valid": ledger_valid,
    "template_baseline_valid": template_baseline_valid,
    "promises_fulfilled": promises_fulfilled,
    "density_review_valid": density_review_valid,
    "length_bounds_valid": length_bounds_valid,
}
