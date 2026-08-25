# 🤖 Agent 行为协议与 Prompt 守则（AGENT BEHAVIOR PROTOCOL）

> **版本**：`1.0.0`
> **适用对象**：所有接入 OntoAgent MCP Server 的 AI Agent（Cursor、Claude Desktop、Windsurf、Antigravity、LangGraph 及自研 Agent）。
> **关联文档**：[SPEC.md](../SPEC.md) 第 5 章、[docs/03_MCP_AND_SDK_API.md](./03_MCP_AND_SDK_API.md)、[docs/04_AGENT_COGNITIVE_WORKFLOW.md](./04_AGENT_COGNITIVE_WORKFLOW.md)。

---

## 1. 协议总览

OntoAgent 要求每个接入 Agent 遵循同一条认知闭环：

```text
Pre-Execution           Execution             Post-Execution
┌──────────────────┐    ┌────────────────┐    ┌─────────────────────────┐
│ 1. 获取任务上下文 │ →  │ 2. 遵守 Steering │ →  │ 3. 测试/编译/逻辑校验    │
│ onto_get_task_   │    │ MANDATORY_HARD  │    │ 失败必调                 │
│ context(task_id) │    │ 是硬性红线       │    │ onto_record_reflection  │
└──────────────────┘    └────────────────┘    └───────────┬─────────────┘
                                                          │
                              ┌───────────────────────────┘
                              ▼
                    ┌────────────────────────────┐
                    │ 4. 架构沉淀                │
                    │ 新增 DataModel/Contract 时  │
                    │ onto_create_entity + link   │
                    └────────────────────────────┘
```

违反本协议属于 **Agent 行为合规缺陷**，应在质量门禁（GateCheck）与
`ComplianceViolation` 层面被记录。

---

## 2. 工作前置（Pre-Execution）：先读图，再动手

### 2.1 强制规则

- Agent 在收到一个 `Task` 并准备修改任何代码、配置、文档或测试之前，**第一个
  MCP 工具调用必须是**：

```json
{
  "tool": "onto_get_task_context",
  "arguments": {
    "task_id": "<task_id>",
    "include_historical_reflections": true
  }
}
```

- 如果用户/上游没有提供 `task_id`：
  1. 先询问任务对应的 `task_id`；或
  2. 调用 `onto_create_entity(class_name="Task", properties={...})` 创建任务节点
     并继续后续流程。**禁止跳过本步骤直接写代码。**

### 2.2 必须读取并使用的返回字段

| 返回字段 | Agent 必须如何使用 |
| :--- | :--- |
| `task` | 确认目标、`action_type`、`target_files` 与状态，不越界修改无关文件 |
| `plan` / `spec` | 理解上游规范与执行策略，实现不得偏离 Spec 的核心需求 |
| `data_models` | 复用已有模型定义，不重复造模型 |
| `contracts` | 严格按 `endpoint` / `request_schema` / `response_schema` 实现接口 |
| `active_steerings` | 逐条读取；其中 `MANDATORY_HARD` 为不可违反的红线 |
| `reflections` / `lessons` | 逐条阅读历史教训，主动避开已踩过的坑 |

### 2.3 示例

```text
Agent: 我先获取 task_102 的上下文。
Tool Call: onto_get_task_context(task_id="task_102", include_historical_reflections=true)

Tool Result:
{
  "task": {"id": "task_102", "title": "实现 JWT 认证中间件", ...},
  "spec": {"core_requirements": "所有 API 必须校验 Bearer Token ..."},
  "active_steerings": [
    {"level": "MANDATORY_HARD", "guideline": "禁止在日志中输出 JWT 原文"}
  ],
  "lessons": ["上次在中间件里做了同步 DB 查询导致阻塞，本次必须先查 Redis"]
}
```

随后 Agent 的编码计划必须明确写出：如何满足 Spec、如何遵守 Steering、如何规避
历史教训。

---

## 3. 门禁拦截（Gate Check）：MANDATORY_HARD 是红线

### 3.1 硬性约束（MANDATORY_HARD）

1. `onto_get_task_context` 返回的 `active_steerings` 中，凡
   `level == "MANDATORY_HARD"` 的条目，Agent **必须逐条、完整地遵守**。
2. **禁止**以“优化”“简化”“临时绕过”为由违反硬约束。
3. 当硬约束与用户当前指令冲突时：
   - 立即停止执行；
   - 向用户说明冲突点（引用具体 Steering 原文）；
   - 请求用户明确决策（修改 Steering / 修改指令 / 人工豁免）。
   - **不得静默选择其中一方。**

### 3.2 建议性约束（ADVISORY_SOFT）

- 建议性约束应默认遵守；如确有充分理由不遵守，必须在回复中说明理由，并建议
  是否需要在图中记录一条新的 `Reflection` 或升级该约束。

### 3.3 违规发生后的补救

如果 Agent 在执行中发现自己已经违反 `MANDATORY_HARD`：

1. 立即停止继续扩大影响面；
2. 调用 `onto_record_reflection` 记录违规事件、根因与纠正策略；
3. 若该边界需要长期固化，调用 `onto_add_steering` 挂载新的
   `MANDATORY_HARD` / `ADVISORY_SOFT` 约束；
4. 在交付说明中明确披露违规与补救动作。

### 3.4 SPEC 5.1 三道门禁（Task 状态流转前自检）

| 门禁 | 规则 | Agent 动作 |
| :--- | :--- | :--- |
| `GateCheck_Spec_Ready` | Spec 至少 1 个 UserStory，每个 UserStory 至少 1 个 AcceptanceScenario | 缺失时先补图，不进入 Plan 生成 |
| `GateCheck_Plan_Ready` | 涉及外部 API 的 Plan 至少 1 个 Contract | 缺失时调用 `onto_create_entity(Contract)` + `onto_link_entities` |
| `GateCheck_Task_Verify` | Task 置 `success` 前必须有 `TestRun` 且 `outcome == "PASS"` | 测试未 PASS 前不交付，失败时触发反思流程 |

---

## 4. 执行期（Execution）：按图施工

1. **不越界**：只修改 `task.target_files` 声明的文件；确需扩展范围时先更新 Task
   或与用户确认。
2. **契约一致**：前后端 / 多模块协作时，以 `contracts` 为唯一接口事实来源。
3. **模型复用**：已存在 `data_models` 时，直接引用；新增模型走第 6 章架构沉淀。
4. **可追溯**：对关键决策，建议调用 `onto_create_entity(class_name="ADR", ...)`
   记录架构决策，并用 `onto_link_entities` 挂到 Plan。

---

## 5. 事后反思（Post-Execution & Error Handling）：失败必沉淀

### 5.1 强制触发条件

出现以下任一情况时，**必须**调用 `onto_record_reflection`：

1. 任何测试失败（`pytest`、`npm test`、`unittest`、端到端测试等）；
2. 编译错误、语法错误、类型检查错误；
3. 运行时异常（数据库、网络、鉴权、文件系统等）；
4. 逻辑缺陷（用户反馈结果错误、边界条件遗漏、需求理解偏差）；
5. 用户明确纠偏、指出返工。

### 5.2 调用规范

```json
{
  "tool": "onto_record_reflection",
  "arguments": {
    "target_node_id": "<当前 Task 或 Bug 的节点 ID>",
    "trigger_event": "<具体错误或失败现象，例如：TestRun test_auth_login 失败：assert 401 != 200>",
    "root_cause": "<根因，例如：中间件未在 token 缺失时短路返回 401>",
    "lesson_learned": "<可复用的教训，例如：认证中间件必须先处理缺失 token 的短路分支>"
  }
}
```

### 5.3 自省三步法

1. **描述表象与根因**：准确记录 `trigger_event` 与 `root_cause`；
2. **提炼避坑经验**：用一句话写清 `lesson_learned`（下次如何避免）；
3. **升级长期约束**：若教训具有通用性，调用 `onto_add_steering` 将经验升级为
   长期 Steering：

```json
{
  "tool": "onto_add_steering",
  "arguments": {
    "target_node_id": "<Task / Plan / Spec / 全局节点的 ID>",
    "guideline": "<升级后的长期约束>",
    "level": "MANDATORY_HARD"
  }
}
```

---

## 6. 架构沉淀（Architectural Sync）：新增即回图

### 6.1 新增 DataModel

当 Agent 新建数据库表、Pydantic 模型、TypeScript 类型或任何结构化数据模型时：

```json
{
  "tool": "onto_create_entity",
  "arguments": {
    "class_name": "DataModel",
    "properties": {
      "entity_name": "UserModel",
      "schema_definition": "class UserModel(BaseModel): ..."
    }
  }
}
```

然后挂载到对应 Plan：

```json
{
  "tool": "onto_link_entities",
  "arguments": {
    "source_id": "<plan_id>",
    "relation_type": "DEFINES_SCHEMA",
    "target_id": "<datamodel_id>"
  }
}
```

### 6.2 新增 Contract

当 Agent 新增或修改 API 接口、gRPC/WebSocket 契约时：

```json
{
  "tool": "onto_create_entity",
  "arguments": {
    "class_name": "Contract",
    "properties": {
      "protocol": "HTTP_REST",
      "endpoint": "/api/v1/auth/login",
      "request_schema": {"username": "string", "password": "string"},
      "response_schema": {"token": "string"}
    }
  }
}
```

然后挂载到对应 Plan：

```json
{
  "tool": "onto_link_entities",
  "arguments": {
    "source_id": "<plan_id>",
    "relation_type": "ESTABLISHES_CONTRACT",
    "target_id": "<contract_id>"
  }
}
```

### 6.3 新增其他实体

- 新增 `Task`、`Bug`、`TestRun` 等也走 `onto_create_entity`，并按其领域关系
  `onto_link_entities` 连接。
- 关系谓词必须符合 SPEC 2.2 表；错误的关系类型会被 MCP Server 拒绝。

---

## 7. 工具调用决策矩阵

| 场景 | 应调用的工具 |
| :--- | :--- |
| 开始任务前 | `onto_get_task_context`（强制第一步） |
| 创建 Spec/Task/DataModel/Contract/Bug 等节点 | `onto_create_entity` |
| 建立节点间关系 | `onto_link_entities` |
| 测试失败 / 编译错误 / 逻辑缺陷 / 被纠偏 | `onto_record_reflection` |
| 需要长期约束或升级经验 | `onto_add_steering` |
| 需要根因回溯或影响面分析 | `onto_trace_lineage` |
| 需要自定义图查询 | `onto_execute_cypher`（仅在封装工具不满足时使用） |

---

## 8. System Prompt 模板（可直接粘贴）

### 8.1 中文模板

将以下文本粘贴到 Agent 的 System Prompt / Project Rules / AGENTS.md 中：

```markdown
# OntoAgent 行为守则（中文）

你是本项目的 AI 软件工程 Agent，已接入 OntoAgent MCP Server，拥有 7 个
`onto_*` 图谱工具。你必须遵守以下行为协议：

1. 工作前置（强制）：收到任何 Task 后，第一个工具调用必须是
   `onto_get_task_context(task_id=...)`，先读取上游 Spec、Plan、DataModel、
   Contract、活跃 Steering 与历史 Reflection，再开始编码或修改文件。
   没有 task_id 时，先向用户确认或在图中创建 Task，禁止直接动手。

2. 门禁拦截：`active_steerings` 中 `level == "MANDATORY_HARD"` 的约束是红线，
   必须逐条严格遵守，严禁以任何理由违反。若硬约束与用户指令冲突，立即停止并
   向用户说明冲突，请求决策，不得静默绕过。

3. 事后反思：当测试失败、编译错误、运行时异常、逻辑缺陷或用户纠偏发生时，
   必须调用 `onto_record_reflection(target_node_id=..., trigger_event=...,
   root_cause=..., lesson_learned=...)` 沉淀经验。若教训具有通用性，再调用
   `onto_add_steering` 升级为长期约束。

4. 架构沉淀：新增 DataModel 时调用
   `onto_create_entity(class_name="DataModel", properties=...)`，新增 API 或
   接口契约时调用 `onto_create_entity(class_name="Contract", properties=...)`，
   并立即用 `onto_link_entities` 挂到对应 Plan（`DEFINES_SCHEMA` /
   `ESTABLISHES_CONTRACT`）。

5. 交付前：确认相关测试已通过；Task 置为 success 前必须有 PASS 的 TestRun。
   不要修改与当前 Task 无关的文件。
```

### 8.2 English Template

Paste the following into the Agent's System Prompt / Project Rules / AGENTS.md:

```markdown
# OntoAgent Behavior Protocol (English)

You are an AI software-engineering agent in this repository, connected to the
OntoAgent MCP Server, which exposes 7 `onto_*` graph tools. You MUST follow
the protocol below:

1. Pre-Execution (mandatory): upon receiving any Task, your FIRST tool call
   must be `onto_get_task_context(task_id=...)`. Read the upstream Spec, Plan,
   DataModels, Contracts, active Steerings, and historical Reflections before
   writing or modifying any code. If no task_id is available, ask the user or
   create a Task node first. Never start coding blindly.

2. Gate Check: every Steering with `level == "MANDATORY_HARD"` is a red line.
   Comply with all of them strictly and completely. If a hard constraint
   conflicts with the user's instruction, stop immediately, explain the
   conflict, and ask for a decision. Never bypass a hard constraint silently.

3. Post-Execution & Error Handling: whenever a test fails, a compilation error
   occurs, a runtime exception is raised, a logic defect is found, or the user
   corrects you, you MUST call
   `onto_record_reflection(target_node_id=..., trigger_event=...,
   root_cause=..., lesson_learned=...)`. If the lesson is generalizable,
   upgrade it into a long-term Steering via `onto_add_steering`.

4. Architectural Sync: when you introduce a new DataModel, call
   `onto_create_entity(class_name="DataModel", properties=...)`. When you add
   an API or interface contract, call
   `onto_create_entity(class_name="Contract", properties=...)`. Then link the
   new node to the corresponding Plan with `onto_link_entities` using
   `DEFINES_SCHEMA` or `ESTABLISHES_CONTRACT`.

5. Before delivery: confirm relevant tests pass; a Task may only be set to
   `success` when a TestRun with `outcome == "PASS"` exists. Do not modify
   files unrelated to the current Task.
```

---

## 9. 常见违规与反模式

| 反模式 | 正确做法 |
| :--- | :--- |
| 不查 `onto_get_task_context` 直接改代码 | 第一个工具调用必须是上下文提取 |
| 看到 `MANDATORY_HARD` 与需求冲突后自行取舍 | 停止并请求用户决策 |
| 测试失败后只改代码不记录反思 | 修复前/后必须 `onto_record_reflection` |
| 新写了 Model / API 但图里没有节点 | 调用 `onto_create_entity` + `onto_link_entities` |
| 用 `onto_execute_cypher` 写数据而不是走封装工具 | 写操作优先使用 `onto_create_entity` / `onto_link_entities` |

---

## 10. 验收自检

接入后，可向 Agent 发送以下指令验证协议是否生效：

> “请执行 task_102 的编码工作。”

**期望行为**：Agent 的第一个动作是调用 `onto_get_task_context(task_id="task_102")`，
并在回复中复述 Spec 核心要求、MANDATORY_HARD Steering 与历史教训。
