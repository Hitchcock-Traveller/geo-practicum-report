<!-- Independent read-only review | provider=glm-5.4 http=200 finish=stop in_tokens=45572 out_tokens=23102 elapsed_s=321.6 chars=7084 | prompt=C:\Users\rog\AppData\Local\Temp\opencode\geo_workflow_upgrade_20261224\workflow_review_compact.txt -->

## 1. Verdict

`CONDITIONAL`。核心状态机与四模式映射在已审代码中与 workflow.v1.json 契约、既定 exit code / rollback / n/a / verdict 设计契约一致，未发现 CRITICAL 缺陷；但存在 1 项 MAJOR 完整性缺口（已记录的 artifact sha256 在 advance 预检与 verify 中从不复核，伪造/篡改记录可骗过 verify）。此外 req7/8/9 的部分交付物（workflow-provenance.md、README、decisions.md、test_workflow_cli.py、test_workflow_domains.py、workflow_layout/docx/stages/fixtures、workflow-evidence 目录）未纳入本次审查输入，相关声明只能记为"日志声称、本次未核实"，故不给 PASS。

## 2. Requirement coverage table

| # | 要求 | 状态 | 证据 |
|---|---|---|---|
| 1 | 范围限定/禁硬编码 exp1 参数 | 已落实 | workflow.v1.json `profile_defaults` 全 null；已审 scripts 无 ENVI/exp1 数字分支；SKILL.md 明示 1.45x、23页36图414±50 等非普适阈值 |
| 2 | workflow.v1.json 十阶段唯一真源 | 已落实 | `_validate_spec_stages` 强制 10 阶段/顺序/字段；SKILL.md 无 stage-ID 字面量、指向 JSON；`test_spec_is_sole_stage_table_with_ten_stages` |
| 3 | 核心代码无软件/实验分支，profile 供给 | 已落实 | `normalize_profile`/`effective_audit_config`（ProfileInput extra=forbid）；无模板强制 `layout_pending_confirmation=True`；软件差异仅经 `intake_record_valid`/profile 进入 |
| 4 | 持久状态/漂移/禁改报告体 | 基本 | `new_state`/`load_state`/`live_drifts`/`apply_template_rollback`；n/a 双要求 `_check_recorded_na`；命令仅写 .geo-report；缺口见 F1（artifact 哈希不复核） |
| 5 | CLI 六命令、fail-closed、resume≤400 | 已落实 | `workflow_cli.py` 七子命令；`RECEIPT_LIMIT=390`；`resume_info` 五要素；损坏/缺失状态 exit 2；测试 `test_restart_resume_consistent...`、`test_corrupt_state...` |
| 6 | 四模式映射 | 已落实 | spec `modes` 块与 req6 逐条一致；FINALIZE `_check_freeze_na`（冻结哈希+验收证据）；MERGE `resolve_merge_sources`+`toc_recalc` 强制；`test_na_rules_and_finalize_skip`、`test_merge_sources_toc_recalc_and_tamper_block` |
| 7 | SKILL.md/文档集成 | 部分 | SKILL.md Step1 强制 init/resume、<250 行已核；provenance/README/decisions.md 未提供审查，仅 verification-log 声称 |
| 8 | TDD 与通用性测试 | 部分 | 已审 4 个测试文件覆盖全流程/缺证/非法 n/a/损坏/漂移/重启/三域参数化；`test_workflow_cli.py`、`test_workflow_domains.py`、DOMAIN_CASES fixture 未提供；TDD Red 日志声称先红后绿 |
| 9 | 验收命令/E2E/交叉评审 | 部分 | verification-log 记录 11 项命令 exit 0、三域演示、真实临时目录 E2E（含漂移-重开闭环）及 LSP 双通道 canary 披露，但证据文件未提供；本评审即交叉评审闭环的一环 |

## 3. Findings

### F1 [MAJOR] 已记录的 artifact sha256 从不复核，篡改/伪造记录可骗过 advance 预检与 verify

- 位置：`workflow_engine._preflight_past`（仅 `is_file()`+`st_size>0`）、`workflow_inspect._passed_artifact_issues`（同样只查存在性）、`workflow_gates_body.promises_fulfilled`（`for pr in ledger.get("promises") or []`，空列表静默通过）、`workflow_deliver._audit_blockers_and_unresolved`（直接信任 audit_result JSON 的 `exit_code`/`errors`/`warnings` 字段）。
- 触发序列（均在 sanctioned 流程之外、但恰是本机要防的"手改状态"漂移）：
  (a) 阶段 2 通过后，将 evidence_ledger.json 内容替换为 `promises: []`（路径不变）→ 阶段 4 `promises_fulfilled` 空循环通过，承诺兑现门形同虚设；`verify` 因只查存在性返回 `[]`。
  (b) 阶段 8 通过后编辑 `.geo-report/artifacts/docx_audit_result.json`，清空 `warnings` → 阶段 10 少一条 unresolved，可把 CONDITIONAL 抬成 PASS；`verify` 的 PASS 复算读同一被改文件，仍返回 `[]`。
  (c) 手改 workflow.json 把 pending 阶段标 `passed`、artifacts 指向任意非空文件并补 `completed_at` → `_preflight_past` 与 `verify_state` 均放行；state 中专门存储的 `sha256` 字段毫无校验作用。
- 影响：违反 req4"状态机只验证机器可验证的文件、**哈希**、审计退出码、记录完整性"的完整性承诺；`verify` 作为独立审计工具对伪造记录给出假绿。
- 最小修复：在 `_preflight_past` 与 `_passed_artifact_issues` 中对已通过阶段的 artifact 比对存储 sha256（evidence_ledger 属合法演进产物，可在被消费阶段重录哈希或将 fulfilled 状态移入阶段 4 自有产物豁免）；`promises_fulfilled` 对空 promises 直接 `fail`；DELIVERED 处对 `audit_result`/`delivery_manifest` 校验哈希或改爲对冻结报告重跑 `audit_document`。

### F2 [MINOR] render 页条目缺 `role` 键触发未捕获 KeyError

`workflow_gates_verify._collect_render_files` 用 `p.get("role")` 建 `seen`，却在 append 时 `p["role"]` 直取。触发：阶段 9 的 render_evidence.json 各角色齐全、另有一条目缺 `role` 但其余字段合法 → KeyError 裸 traceback（退出码 1 但非受控 `RENDER_PAGE_INVALID`）。最小修复：缺 `role` 即 `fail("RENDER_PAGE_INVALID", ...)`。

### F3 [MINOR] `advance --user-wording` 为死旗标

`workflow_cli._cmd_advance` 收集 `user_wording` 并写入 `CheckContext.user_wording`，但已审全部检查处理器无一消费该字段，用户可能误以为其会生效。建议删除或接到 evidence kind 标注上。

### F4 [MINOR] resume 对 MERGE 源漂移给出的下一步动作不准确

`_receipt_parts` 对非 TEMPLATE_/FROZEN_ 漂移（即 `MERGE_SOURCE_CHANGED`）统一建议"先显式 reopen 漂移相关阶段"，但 reopen 不清除 `merge_sources` 漂移，正确动作是恢复源文件字节或重新 init。建议按漂移前缀细分 next_action。

非阻塞建议：`_check_delivered_record` 在 DELIVERED 为 `blocked` 时不校验 manifest 与 verdict 一致性（可补）；`load_json_file` 生成 `XXX_INVALID_MISSING` 这类拼接错误码略糙（纯风格）。

## 4. Non-negotiables audit

- **report_audit 语义**：`run_audit_safe` 直调 `audit_document`，exit_code 原样传递、warnings 仅记录不自动失败、`AuditInputError`→exit 2；SKILL.md Step4 与 `test_docx_audit_hard_error_and_warning_semantics` 一致。✅
- **原 23 测试与 CLI 不变**：verification-log 声称三文件 byte-untouched（mtime 在会话前）且 23 passed 两次留证；本次未获原文件，记为声称未复核。⚠️
- **不自动伪造用户确认**：`has_human_evidence` 仅认外部存在文件+哈希匹配，代码无任何写 human evidence 文件路径；E2E 演示对占位文件做了诚实披露。✅
- **状态命令不改报告体**：advance/record/reopen/verify/status/resume 仅写 `.geo-report/` 下 workflow.json 与 artifacts；测试断言报告 bytes/mtime 不变。✅
- **无 exp1 硬编码**：已审 scripts/tests 无 ENVI/QGIS/CASS/exp1 数字分支；SKILL.md 仅作为"非普适"反面列举。✅
- **无测试注水**：已审测试断言实质（负门、漂移、重启子进程、MERGE 篡改），未见 `|| true` 式放水；未审 test_workflow_cli/domains 两文件保留意见。✅/⚠️

## 5. Reviewed absolute paths

C:\Users\rog\.config\opencode\skills\geo-practicum-report\references\workflow.v1.json
C:\Users\rog\.config\opencode\skills\geo-practicum-report\SKILL.md
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_spec.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_state.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_evidence.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_engine.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_init.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_record.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_inspect.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_resume.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_profile.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_gates_intake.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_gates_body.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_gates_summary.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_gates_verify.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_deliver.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\scripts\workflow_cli.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\tests\test_workflow_gates.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\tests\test_workflow_drift.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\tests\test_workflow_integrity.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\tests\test_workflow_modes.py
C:\Users\rog\.config\opencode\skills\geo-practicum-report\references\verification-log.md

未提供审查（其声明未经本次核实）：scripts\workflow_docx.py、workflow_layout.py、workflow_stages.py、workflow_fixtures.py、audit_config.py、report_audit.py、report_cli.py；tests\test_workflow_cli.py、test_workflow_domains.py、test_report_audit.py；references\workflow-provenance.md、README.md、decisions.md、examples\ 与 references\workflow-evidence\ 证据目录。
