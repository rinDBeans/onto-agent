# 📋 SYSTEM SPECIFICATION: OntoAgent (SE-Ontology Cognitive Engine)

> **Document Status**: `APPROVED` & `READY FOR IMPLEMENTATION`  
> **Version**: `1.0.0-PROD-SPEC`  
> **Target Audience**: Downstream Engineering Agents, Core Developers, System Architects  
> **Date**: `2026-08-24`

---

## 1. 概述与目标定义 (Executive Summary & Goals)

### 1.1 背景与核心痛点 (Problem Statement)
当前主流 Coding Agent（如 Devin、Cursor、Cline 等）在处理长生命周期、多模块的复杂软件项目时，存在以下结构性缺陷：
- **无状态/弱状态上下文**：纯文本上下文窗口有限，导致 Agent 在迭代数轮后遗忘最初的业务规范（`Spec`）与架构决策（`ADR`）。
- **缺乏因果图谱推演**：无法对测试异常、Bug 产生进行跨模块全链路因果回溯（`Lineage Tracing`）。
- **缺乏确定性自省约束**：Agent 的自纠错多为单次临时 Prompt，无法将犯错经验（`Reflection`）和规则约束（`Steering`）沉淀为全局长期记忆。

### 1.2 系统目标 (System Goals)
1. **建立结构化世界模型**：构建覆盖需求、架构、任务、代码、测试、运维及认知的软件工程本体（TBox）。
2. **精准子图投喂 (Graph RAG)**：Agent 执行任意 `Task` 时，通过图拓扑（2-Hop）抽取强相关上下文，使上下文有效信噪比提升 80% 以上。
3. **闭环认知自省**：实现「事前 Steering 引导 $\rightarrow$ 任务执行 $\rightarrow$ 门禁 GateCheck 校验 $\rightarrow$ 异常 Reflection 反思 $\rightarrow$ 规则升级」的自进化闭环。
4. **零门槛标准接入**：通过 MCP (Model Context Protocol) 协议与标准 Python SDK，无缝赋能任意第三方 IDE 或 Agent 框架。
5. **双重视角可视化**：提供分层 Schema 架构图（复刻图 1）与 3D/2D 实例星系图（复刻图 2）。

### 1.3 非目标 (Non-Goals)
- 本系统本身不是一个单一的 LLM，也不是纯 IDE 界面；它是一个**图结构工作记忆与本体驱动的中间件与引擎**。
- 不绑定特定商业 LLM，完全解耦。

---

## 2. 形式化本体元模型规范 (Formal TBox Specification)

### 2.1 实体概念域定义 (Entity Classes)

```
[ Domain: Product & Requirements ]
├── Project: (id: UUID, name: String, repo_url: String, created_at: Timestamp)
├── Idea: (id: UUID, raw_content: Text, source: Enum)
├── Feature: (id: UUID, title: String, priority: Enum[P0..P3], status: Enum)
├── Spec: (id: UUID, title: String, markdown_content: Text, version: String, status: Enum)
├── UserStory: (id: UUID, as_a: String, i_want: String, so_that: String)
├── AcceptanceScenario: (id: UUID, given: Text, when: Text, then: Text)
├── ClarifyQuestion: (id: UUID, question: Text, answer: Optional[Text], resolved: Bool)
├── AnalysisReport: (id: UUID, summary: Text, risk_level: Enum)
└── ArchiveReport: (id: UUID, summary: Text, archive_date: Timestamp)

[ Domain: Architecture & Execution ]
├── Plan: (id: UUID, goal: Text, execution_strategy: Text, status: Enum)
├── Task: (id: UUID, title: String, action_type: Enum, target_files: List[String], status: Enum)
├── DataModel: (id: UUID, entity_name: String, schema_definition: Text/JSON)
├── ADR: (id: UUID, title: String, context: Text, decision: Text, consequences: Text, status: Enum)
├── Contract: (id: UUID, protocol: Enum, endpoint: String, request_schema: JSON, response_schema: JSON)
├── Checklist: (id: UUID, category: String)
└── ChecklistItem: (id: UUID, text: String, checked: Bool)

[ Domain: Quality & Reliability ]
├── TestSuite: (id: UUID, suite_name: String, scope: String)
├── TestCase: (id: UUID, name: String, steps: Text, expected_output: Text)
├── TestRun: (id: UUID, outcome: Enum[PASS, FAIL, SKIP, ERROR], duration_ms: Int, stdout_log: Text)
├── Bug: (id: UUID, title: String, root_cause: Text, severity: Enum[BLOCKER, CRITICAL, MAJOR, MINOR], status: Enum)
├── GateCheck: (id: UUID, rule_name: String, passed: Bool, reason: Text)
└── ComplianceViolation: (id: UUID, policy_name: String, severity: Enum, violation_detail: Text)

[ Domain: CI/CD & Observability ]
├── JenkinsJob: (id: UUID, job_name: String, branch: String)
├── JenkinsBuild: (id: UUID, build_number: Int, result: String)
├── JenkinsBuildLog: (id: UUID, log_chunk: Text)
├── ServiceLog: (id: UUID, level: String, message: Text, trace_id: String)
├── ExecutionLog: (id: UUID, step_name: String, agent_action: Text)
├── Measurement: (id: UUID, timestamp: Timestamp)
├── Metric: (id: UUID, name: String, value: Float, unit: String)
└── Dimension: (id: UUID, dimension_key: String, dimension_value: String)

[ Domain: Agent Cognition & Governance ]
├── Steering: (id: UUID, guideline: Text, level: Enum[MANDATORY_HARD, ADVISORY_SOFT], active: Bool)
└── Reflection: (id: UUID, trigger_event: Text, root_cause: Text, lesson_learned: Text, corrective_strategy: Text)
```

### 2.2 拓扑关系与基数约束 (Relations & Cardinality)

| 关系谓词 (Relation) | 源类型 (Source) | 目标类型 (Target) | 基数 (Cardinality) | 级联语义 |
| :--- | :--- | :--- | :--- | :--- |
| `HAS_IDEA` | `Project` | `Idea` | $1 : N$ | CASCADE |
| `HAS_FEATURE` | `Project` | `Feature` | $1 : N$ | CASCADE |
| `FORMALIZED_BY` | `Feature` | `Spec` | $1 : 1..N$ | RESTRICT |
| `DECOMPOSES_TO` | `Spec` | `Plan` | $1 : 1..N$ | CASCADE |
| `BREAKS_DOWN_INTO` | `Plan` | `Task` | $1 : 1..N$ | CASCADE |
| `DEFINES_SCHEMA` | `Plan` | `DataModel` | $1 : N$ | SET_NULL |
| `RECORDS_DECISION` | `Plan` | `ADR` | $1 : N$ | RESTRICT |
| `ESTABLISHES_CONTRACT` | `Plan` | `Contract` | $1 : N$ | RESTRICT |
| `DEFINES_STORY` | `Spec` | `UserStory` | $1 : N$ | CASCADE |
| `CONTAINS_SCENARIO` | `UserStory` | `AcceptanceScenario` | $1 : N$ | CASCADE |
| `PRODUCES_BUG` | `Task` | `Bug` | $1 : N$ | SET_NULL |
| `REPRODUCED_BY` | `Bug` | `TestCase` | $1 : N$ | RESTRICT |
| `VALIDATED_BY` | `Task` | `TestCase` | $N : N$ | RESTRICT |
| `EXECUTED_IN` | `TestCase` | `TestRun` | $1 : N$ | CASCADE |
| `GOVERNED_BY` | `*` (Any Node) | `Steering` | $N : N$ | DISCONNECT |
| `CRITIQUED_BY` | `*` (Any Node) | `Reflection` | $N : N$ | DISCONNECT |
| `DETECTS_VIOLATION` | `GateCheck` | `ComplianceViolation` | $1 : N$ | CASCADE |
| `MITIGATED_BY` | `ComplianceViolation` | `Steering` | $N : 1$ | RESTRICT |

---

## 3. 图存储与查询引擎实现规范 (Storage & Engine Spec)

### 3.1 默认存储选型：内嵌式 KùzuDB
1. **零外部守护进程**：所有数据存储于本地目录 `.onto_data/kuzu.db`。
2. **DDL 初始化机制**：
   - 系统首次启动时，执行 `CREATE NODE TABLE ...` 和 `CREATE REL TABLE ...` 脚本。
   - 所有主键采用统一格式：`{class_prefix}_{uuid4}`（例如 `spec_3fa85f64-...`）。

### 3.2 核心 Cypher 查询原语 (Core Cypher Primitives)

#### 1. 任务子图上下文抽取 (Task Subgraph Extraction)
```cypher
MATCH (t:Task {id: $task_id})
OPTIONAL MATCH (p:Plan)-[:BREAKS_DOWN_INTO]->(t)
OPTIONAL MATCH (s:Spec)-[:DECOMPOSES_TO]->(p)
OPTIONAL MATCH (p)-[:DEFINES_SCHEMA]->(dm:DataModel)
OPTIONAL MATCH (p)-[:ESTABLISHES_CONTRACT]->(c:Contract)
OPTIONAL MATCH (t)-[:GOVERNED_BY]->(st:Steering {active: true})
OPTIONAL MATCH (t)-[:CRITIQUED_BY]->(r:Reflection)
RETURN t, p, s, collect(DISTINCT dm) as models, collect(DISTINCT c) as contracts, 
       collect(DISTINCT st) as steerings, collect(DISTINCT r) as reflections
```

#### 2. 全链路根因回溯 (Bug Lineage Traceback)
```cypher
MATCH (b:Bug {id: $bug_id})<-[:PRODUCES_BUG]-(t:Task)<-[:BREAKS_DOWN_INTO]-(p:Plan)<-[:DECOMPOSES_TO]-(s:Spec)
OPTIONAL MATCH (s)<-[:FORMALIZED_BY]-(f:Feature)
RETURN b, t, p, s, f
```

---

## 4. MCP Server 接口与通信协议 (MCP Server Protocol Spec)

### 4.1 传输模式 (Transports)
- **Stdio 模式**：通过标准输入输出作为子进程被 Cursor / Claude Desktop 拉起。
- **SSE (Server-Sent Events) / HTTP 模式**：通过 `http://127.0.0.1:8000/sse` 供网络客户端连接。

### 4.2 核心暴露工具列表 (Tools Index)

| Tool Name | Input Arguments | Output Result |
| :--- | :--- | :--- |
| `onto_create_entity` | `class_name: str`, `properties: dict` | `node_id: str`, `created_at: str` |
| `onto_link_entities` | `source_id: str`, `relation_type: str`, `target_id: str`, `properties?: dict` | `success: bool` |
| `onto_get_task_context` | `task_id: str`, `include_historical_reflections?: bool` | 结构化上下文 JSON 对象（Task, Spec, Contracts, Active Steerings, Lessons） |
| `onto_record_reflection` | `target_node_id: str`, `trigger_event: str`, `root_cause: str`, `lesson_learned: str` | `reflection_id: str` |
| `onto_add_steering` | `target_node_id: str`, `guideline: str`, `level: "MANDATORY_HARD" \| "ADVISORY_SOFT"` | `steering_id: str` |
| `onto_trace_lineage` | `start_node_id: str`, `direction: "UPSTREAM" \| "DOWNSTREAM"` | `path_nodes: list`, `path_edges: list` |
| `onto_execute_cypher` | `cypher_query: str`, `params?: dict` | `records: list[dict]` |

---

## 5. 认知状态流转与门禁规则 (Cognitive & Gatekeeper Rules)

### 5.1 门禁规则定义 (GateCheck Rules)
1. **Spec 准入门禁 (`GateCheck_Spec_Ready`)**：
   - 规则：Spec 必须至少关联 1 个 `UserStory`，且每个 `UserStory` 必须包含至少 1 个 `AcceptanceScenario`。
   - 未满足时：阻止自动生成 `Plan`。
2. **Plan 准入门禁 (`GateCheck_Plan_Ready`)**：
   - 规则：涉及外部 API 调用的 Plan 必须显式定义至少 1 个 `Contract`。
   - 未满足时：标记 `ComplianceViolation`，并通知 Agent 补充契约。
3. **Task 交付门禁 (`GateCheck_Task_Verify`)**：
   - 规则：Task 状态变更为 `success` 前，必须存在对应的 `TestRun` 且 `outcome == 'PASS'`。
   - 未满足时：强制触发 `Bug` 节点创建并挂载 `Reflection`。

---

## 6. 前端看板与可视化规格 (Visualization Specification)

### 6.1 分层架构视图 (Layered Schema View - 图 1 规范)
- **引擎**：`@xyflow/react` + `dagre`。
- **排版方向**：`Top-to-Bottom` (TB)，自顶向下分为 5 个逻辑层：
  1. `Project / Idea / Feature` (顶层输入)
  2. `Spec / Reports / GateCheck` (规范层)
  3. `Plan / Contract / ADR / DataModel` (架构层)
  4. `Task / Checklist / Bug / TestCase` (执行与质控层)
  5. `TestRun / JenkinsBuild / Logs / Metrics` (度量与运行时层)
- **交互**：支持节点展开/折叠，动态高亮所选类的所有实例关联。

### 6.2 3D 实例星系视图 (3D Instance Nebula View - 图 2 规范)
- **引擎**：`3d-force-graph` (WebGL)。
- **左侧控制面板**：
  - `LABEL THRESHOLD`: 输入框设定度数阈值（默认 20）。
  - `FORCE PARAMS`: Link Distance 滑动条 (0-500, 默认 200)，Repulsion 滑动条 (-1000-0, 默认 -600)。
  - `CLASS FILTER`: 带颜色指示点的多选 Checkbox 列表，支持一键 `[All]` / `[None]`。
- **节点着色映射表**：
  - `Spec`/`Feature`: 橙红 `#FF5722`
  - `Plan`/`Task`: 翠绿 `#00E676`
  - `DataModel`/`Contract`: 青绿 `#00BFA5`
  - `TestCase`/`TestRun`: 宝蓝 `#2979FF`
  - `Bug`: 绯红 `#FF1744`
  - `Steering`/`Reflection`: 紫罗兰 `#D500F9`
  - `Log`/`Message`: 浅灰蓝 `#78909C`

---

## 7. 交付物验收标准 (Acceptance Criteria & Test Matrix)

| 模块 | 验收项 (Given-When-Then) |
| :--- | :--- |
| **存储层** | **Given** 一个新初始化的项目，**When** 调用 `create_node` 和 `link`，**Then** KùzuDB 成功落盘，且通过 Cypher 可精准单跳与多跳查出三元组。 |
| **上下文抽取** | **Given** 一个包含 Spec、Contract 与 Steering 的 Task，**When** 调用 `onto_get_task_context(task_id)`，**Then** 返回包含完整因果上游的 Markdown 格式上下文，延迟小于 30ms。 |
| **认知反思** | **Given** 某任务测试执行失败，**When** 调用 `onto_record_reflection`，**Then** 图谱中新增 `Reflection` 节点，并建立 `(Task)-[:CRITIQUED_BY]->(Reflection)` 边。 |
| **MCP Server** | **Given** Cursor / Claude Desktop 配置了本 MCP Server，**When** Agent 在对话中执行 Tool Call，**Then** 工具调用在 100ms 内正确响应并返回标准 JSON。 |
| **3D 看板** | **Given** 数据库中存在 10,000 个实例节点，**When** 浏览器打开 Dashboard，**Then** 3D 星系力导向图稳定在 60 FPS 渲染，分类过滤无卡顿。 |
