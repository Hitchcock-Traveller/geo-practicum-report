"""Deterministic <=400-character resume receipt builder (read-only)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from workflow_spec import (
    RECEIPT_LIMIT,
    load_spec,
    required_outputs_for,
    stage_by_id,
    stage_ids,
)
from workflow_state import live_drifts, load_state

if TYPE_CHECKING:
    from pathlib import Path


def _receipt_parts(
    state: dict[str, Any], defn: dict[str, Any], drifts: list[str]
) -> tuple[str, str, list[str], str, str]:
    cur, mode = state["current_stage"], state["mode"]
    mode_def, all_ids = defn["modes"][mode], stage_ids(defn)
    if cur is None:
        head = f"已完成({len(all_ids)}/{len(all_ids)}) | 模式: {mode}"
        req_list: list[str] = []
        gate_label = "流程已走完；改动须先显式reopen"
    else:
        st_def = stage_by_id(defn, cur)
        head = f"{cur} ({st_def['order']}/{len(all_ids)}) | 模式: {mode}"
        req_list = required_outputs_for(defn, mode, cur)
        gate_label = str(st_def.get("gate_label") or st_def["name"])
    if set(mode_def["mandatory_stages"]) == set(all_ids):
        must_part = "十阶段全强制禁跳级/n/a"
    else:
        must_part = "强制不可n/a:" + ",".join(mode_def["mandatory_stages"])
    if drifts and any(d.startswith("TEMPLATE_") for d in drifts):
        next_action = "模板已变：先执行 advance 退回基线重测"
    elif drifts and any(d.startswith("MERGE_SOURCE_") for d in drifts):
        next_action = "源报告已变：恢复原字节或重新init（重开无效）"
    elif drifts:
        next_action = "先显式 reopen 漂移相关阶段（当前禁推进）"
    elif cur is None:
        next_action = "核对交付清单后提交；修改须先 reopen"
    else:
        next_action = "执行当前阶段工作备齐产物后 advance"
    return head, must_part, req_list, f"{gate_label}; {must_part}", next_action


def resume_info(report_dir: Path) -> tuple[str, dict[str, Any]]:
    """Build deterministic <=400-char resume receipt and info from disk only."""
    defn = load_spec()
    state = load_state(report_dir, defn)
    drifts = live_drifts(state)
    drift_txt = "是(" + drifts[0].split(":")[0] + ")" if drifts else "无"
    head, must_part, req_list, gates, next_action = _receipt_parts(state, defn, drifts)
    req_txt = ",".join(req_list) if req_list else "无（已生成交付清单）"
    lines = [
        f"当前阶段: {head}",
        f"漂移: {drift_txt}",
        f"下一步唯一动作: {next_action}",
        f"禁越闸门: {gates}",
        f"必需产物: {req_txt}",
    ]
    receipt = "\n".join(lines).strip()
    if len(receipt) > RECEIPT_LIMIT:
        compact = [
            f"当前阶段: {head.split(' | ')[0]} 漂移: {drift_txt}",
            f"下一步唯一动作: {next_action}",
            f"禁越闸门: {must_part}",
            f"必需产物: {req_txt}",
        ]
        receipt = "\n".join(compact).strip()
    info = {
        "current_stage": state["current_stage"],
        "mode": state["mode"],
        "drift": drifts,
        "drift_detected": bool(drifts),
        "next_action": next_action,
        "forbidden_gates": gates,
        "required_outputs": req_list,
        "delivery_verdict": state.get("delivery_verdict"),
        "receipt_chars": len(receipt),
        "receipt": receipt,
    }
    return receipt, info
