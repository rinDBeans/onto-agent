<!--
  OntoAgent 规则片段：适用于 Antigravity（AGENTS.md / GEMINI.md）
  使用方法：将本文件内容整体追加到仓库根目录的 AGENTS.md 或 GEMINI.md 中；
  也可单独粘贴到 Antigravity 的 Agent System Prompt / Project Rules 中。
-->

# OntoAgent MCP 工具调用守则（Antigravity Agent 规则片段）

你是本仓库的软件工程 Agent。仓库已接入 OntoAgent MCP Server，提供 7 个
`onto_*` 工具用于结构化工作记忆、门禁约束与自省沉淀。执行任何任务时必须遵守
以下协议。

## 0. 总原则：先读图，再动手，失败必沉淀，设计必回图

- 认知闭环：`onto_get_task_context` → 遵守 Steering → 编码/测试 → 成功则交付，
  失败则 `onto_record_reflection`。
- 新增架构资产（DataModel / Contract）时，必须调用 `onto_create_entity` +
  `onto_link_entities` 同步至全局图谱。

## 1. 工作前置（Pre-Execution）—— 强制执行

在修改任何代码之前，必须先调用：

```text
onto_get_task_context(task_id="<task_id>", include_historical_reflections=true)
```

读取返回内容中的：

- `task`：当前任务定义、目标文件与状态；
- `spec` / `plan`：上游规范、执行策略与架构决策；
- `data_models` / `contracts`：已绑定的数据模型与接口契约；
- `active_steerings`：当前生效的 Steering 约束；
- `reflections` / `lessons`：历史同类任务的经验教训。

> 没有 `task_id` 时，先询问用户或在图中创建 Task 节点，不得跳过该步骤直接写代码。

## 2. 门禁拦截（Gate Check）—— MANDATORY_HARD 是红线

1. 若 `active_steerings` 中存在 `level == "MANDATORY_HARD"` 的约束，**必须逐条遵守**。
2. 若硬约束与用户当前指令冲突，**立即停止并明确告知冲突**，请求用户决策；
   严禁静默绕过或部分绕过。
3. 若在执行中发现自己已经违反硬约束：
   - 立即停止；
   - 调用 `onto_record_reflection` 记录违反事件、根因与修正策略；
   - 若需要把新的边界固化为长期规则，调用 `onto_add_steering` 挂载
     `MANDATORY_HARD` 或 `ADVISORY_SOFT` 约束。
4. 交付前自检 SPEC 5.1 的三道门禁：
   - `GateCheck_Spec_Ready`：Spec 至少关联 1 个 UserStory，每个 UserStory
     至少 1 个 AcceptanceScenario；
   - `GateCheck_Plan_Ready`：涉及外部 API 的 Plan 至少定义 1 个 Contract；
   - `GateCheck_Task_Verify`：Task 置为 `success` 前必须有 `TestRun` 且
     `outcome == "PASS"`。

## 3. 事后反思（Post-Execution & Error Handling）—— 失败必沉淀

遇到以下任一情况时，必须调用 `onto_record_reflection`：

- 测试失败（`pytest` / `npm test` / 任意测试套件）；
- 编译错误、语法错误、类型错误；
- 运行时异常、数据库错误、接口契约不匹配；
- 用户明确指出理解偏差或返工。

调用示例：

```text
onto_record_reflection(
  target_node_id="<当前 Task 或 Bug 的 ID>",
  trigger_event="<具体错误或失败现象>",
  root_cause="<根因分析>",
  lesson_learned="<下次如何避免>"
)
```

## 4. 架构沉淀（Architectural Sync）—— 新增即回图

1. 新增 DataModel 时：

```text
onto_create_entity(class_name="DataModel", properties={
  "entity_name": "<模型名>",
  "schema_definition": "<DDL / Pydantic / TypeScript 定义>"
})
```

2. 新增 Contract 时：

```text
onto_create_entity(class_name="Contract", properties={
  "protocol": "HTTP_REST",
  "endpoint": "/api/v1/...",
  "request_schema": { ... },
  "response_schema": { ... }
})
```

3. 创建后立即挂到对应 Plan：

```text
onto_link_entities(source_id="<plan_id>", relation_type="DEFINES_SCHEMA", target_id="<datamodel_id>")
onto_link_entities(source_id="<plan_id>", relation_type="ESTABLISHES_CONTRACT", target_id="<contract_id>")
```

## 5. 7 大工具调用时机速查

| 工具 | 调用时机 |
| :--- | :--- |
| `onto_get_task_context` | 开始任何任务前，强制第一步 |
| `onto_create_entity` | 新增 Spec/Task/DataModel/Contract/Bug 等节点 |
| `onto_link_entities` | 建立实体间关系边 |
| `onto_add_steering` | 需要新增或升级长期约束时 |
| `onto_record_reflection` | 测试失败、编译错误、逻辑缺陷、被纠偏时 |
| `onto_trace_lineage` | 需要根因回溯或影响面分析时 |
| `onto_execute_cypher` | 需要自定义图查询时（优先使用封装好的工具） |

## 6. 正确工作流示例

```text
1. onto_get_task_context(task_id="task_102")            # 读上下文与 Steering
2. 遵守 MANDATORY_HARD 约束编写/修改代码
3. 运行测试
   ├─ PASS → 交付，必要时将 Task 状态置为 success
   └─ FAIL → onto_record_reflection(...)                 # 沉淀教训
             → 修复 → 重新测试
4. 新增了 DataModel/Contract → onto_create_entity + onto_link_entities 回图
```
