# 📑 01. 核心本体元模型规范 (Ontology Schema / TBox Specification)

> 本文档形式化定义了 OntoAgent 的核心本体概念模型（TBox），精确对应系统中的实体（Entity Class）、属性（Attributes）、关联关系（Relations / Predicates）以及拓扑约束。

---

## 1. 本体概念层级全景 (Ontology Class Hierarchy)

```mermaid
classDiagram
    class Project {
        +string id
        +string name
        +string repository_url
        +datetime created_at
    }
    class Idea {
        +string id
        +string description
        +string origin
    }
    class Feature {
        +string id
        +string title
        +string priority
        +string status
    }
    class Spec {
        +string id
        +string title
        +string markdown_content
        +string version
        +string status
    }
    class Plan {
        +string id
        +string goal
        +string execution_strategy
        +string status
    }
    class Task {
        +string id
        +string title
        +string action_type
        +string status
        +int order
    }
    class DataModel {
        +string id
        +string schema_type
        +string fields_json
    }
    class ADR {
        +string id
        +string title
        +string context
        +string decision
        +string consequences
    }
    class Contract {
        +string id
        +string endpoint
        +string protocol
        +string payload_schema
    }
    class Checklist {
        +string id
        +string category
    }
    class ChecklistItem {
        +string id
        +string text
        +bool checked
    }
    class UserStory {
        +string id
        +string as_a
        +string i_want
        +string so_that
    }
    class AcceptanceScenario {
        +string id
        +string given
        +string when
        +string then
    }
    class TestSuite {
        +string id
        +string suite_name
        +string scope
    }
    class TestCase {
        +string id
        +string name
        +string steps
        +string expected_output
    }
    class TestRun {
        +string id
        +string outcome
        +int duration_ms
        +string stdout_log
    }
    class Bug {
        +string id
        +string title
        +string root_cause
        +string severity
        +string status
    }
    class GateCheck {
        +string id
        +string rule_name
        +bool passed
        +string reason
    }
    class ComplianceViolation {
        +string id
        +string policy_name
        +string severity
        +string violation_detail
    }
    class JenkinsJob {
        +string id
        +string job_name
        +string branch
    }
    class JenkinsBuild {
        +string id
        +int build_number
        +string result
    }
    class JenkinsBuildLog {
        +string id
        +string log_chunk
    }
    class ServiceLog {
        +string id
        +string level
        +string message
        +string trace_id
    }
    class ExecutionLog {
        +string id
        +string step_name
        +string agent_action
    }
    class Measurement {
        +string id
        +datetime timestamp
    }
    class Metric {
        +string id
        +string name
        +float value
        +string unit
    }
    class Dimension {
        +string id
        +string dimension_key
        +string dimension_value
    }
    class Steering {
        +string id
        +string guideline
        +string level
        +string target_scope
    }
    class Reflection {
        +string id
        +string trigger_event
        +string lesson_learned
        +string corrective_action
    }

    %% 关联关系
    Project --> Idea : HAS_IDEA
    Project --> Feature : HAS_FEATURE
    Project --> JenkinsJob : BINDS_CI
    Project --> ServiceLog : EMITS_LOG
    
    Idea --> Spec : FORMULATES_INTO
    Feature --> Spec : FORMALIZED_BY
    
    Spec --> UserStory : DEFINES_STORY
    Spec --> Plan : DECOMPOSES_TO
    Spec --> GateCheck : EVALUATED_BY
    Spec --> AnalysisReport : DOCUMENTED_IN
    Spec --> ClarifyQuestion : HAS_CLARIFICATION
    Spec --> ArchiveReport : ARCHIVED_AS
    Spec --> Steering : GOVERNED_BY
    Spec --> Reflection : CRITIQUED_BY

    UserStory --> AcceptanceScenario : CONTAINS_SCENARIO
    UserStory --> TestSuite : VERIFIED_BY

    Plan --> Task : BREAKS_DOWN_INTO
    Plan --> DataModel : DEFINES_SCHEMA
    Plan --> ADR : RECORDS_DECISION
    Plan --> Contract : ESTABLISHES_CONTRACT
    Plan --> Checklist : INCLUDES_CHECKLIST
    Plan --> Steering : GOVERNED_BY
    Plan --> Reflection : CRITIQUED_BY

    Checklist --> ChecklistItem : HAS_ITEM
    
    Task --> Bug : PRODUCES_BUG
    Task --> Steering : GOVERNED_BY
    Task --> Reflection : CRITIQUED_BY
    Task --> TestCase : VALIDATED_BY
    
    Bug --> TestCase : REPRODUCED_BY
    Bug --> Steering : GOVERNED_BY
    Bug --> Reflection : CRITIQUED_BY
    
    TestSuite --> TestCase : CONTAINS_TEST
    TestCase --> TestRun : EXECUTED_IN
    TestCase --> Steering : GOVERNED_BY

    JenkinsJob --> JenkinsBuild : TRIGGERS_BUILD
    JenkinsBuild --> JenkinsBuildLog : GENERATES_LOG
    JenkinsBuild --> TestRun : RUNS_TESTS

    GateCheck --> ComplianceViolation : DETECTS_VIOLATION
    ComplianceViolation --> Steering : MITIGATED_BY

    Measurement --> Metric : MEASURES
    Metric --> Dimension : CATEGORIZED_BY
    ExecutionLog --> Measurement : PRODUCES_METRIC
```

---

## 2. 核心实体定义表 (Entity Specifications)

### 2.1 需求与业务域 (Product & Requirements Domain)

#### `Project` (项目)
- **语义**：顶层软件工程载体。
- **字段**：
  - `id` (UUID, Primary Key)
  - `name` (String, 项目名称)
  - `repository_url` (String, Git 仓库地址)
  - `description` (Text, 简介)
  - `created_at` (DateTime)

#### `Idea` (灵感/想法)
- **语义**：最初始的业务点子或用户痛点描述，未经过结构化提炼。
- **字段**：
  - `id` (UUID, Primary Key)
  - `raw_content` (Text, 原始提示或需求草稿)
  - `source` (String: "user_input" | "agent_brainstorm" | "feishu_message")

#### `Feature` (特性)
- **语义**：从 Idea 提炼出的明确功能模块或业务特性。
- **字段**：
  - `id` (UUID, Primary Key)
  - `title` (String, 特性标题)
  - `priority` (Enum: "P0", "P1", "P2", "P3")
  - `status` (Enum: "draft", "specifying", "implementing", "done")

#### `Spec` (规范/规格书)
- **语义**：系统核心中枢。详尽的需求规格说明书与设计准则。
- **字段**：
  - `id` (UUID, Primary Key)
  - `title` (String, 规范名称)
  - `markdown_content` (Text, 规范全文 Markdown)
  - `version` (String, 如 "v1.0.0")
  - `status` (Enum: "draft", "reviewed", "approved", "archived")

#### `UserStory` (用户故事)
- **语义**：站在用户角色的敏捷需求描述。
- **字段**：
  - `id` (UUID, Primary Key)
  - `as_a` (String, 角色，如 "注册用户")
  - `i_want` (String, 期望诉求)
  - `so_that` (String, 业务价值)

#### `AcceptanceScenario` (验收场景)
- **语义**：基于 BDD (Given-When-Then) 的确定性验收场景。
- **字段**：
  - `id` (UUID, Primary Key)
  - `given` (Text, 前置条件)
  - `when` (Text, 触发行为)
  - `then` (Text, 预期结果)

---

### 2.2 架构与任务执行域 (Architecture & Execution Domain)

#### `Plan` (执行计划)
- **语义**：将 Spec 转化为工程实施的结构化计划。
- **字段**：
  - `id` (UUID, Primary Key)
  - `goal` (Text, 目标陈述)
  - `execution_strategy` (Text, 串行/并行策略)
  - `status` (Enum: "pending", "in_progress", "completed", "failed")

#### `Task` (工程任务)
- **语义**：最小可执行的原子任务单元（通常分配给单个 Agent 工具调用链）。
- **字段**：
  - `id` (UUID, Primary Key)
  - `title` (String, 任务标题)
  - `action_type` (Enum: "code_generation", "refactor", "bug_fix", "config", "test")
  - `target_files` (List[String], 涉及的文件路径)
  - `status` (Enum: "todo", "running", "success", "failed")

#### `DataModel` (数据模型)
- **语义**：数据库表结构、Pydantic/TypeScript 类型定义。
- **字段**：
  - `id` (UUID, Primary Key)
  - `entity_name` (String, 如 "UserModel")
  - `schema_definition` (JSON / DDL / Code, 模型定义代码)

#### `ADR` (Architecture Decision Record / 架构决策)
- **语义**：记录架构上的重大决策、背景及权衡取舍。
- **字段**：
  - `id` (UUID, Primary Key)
  - `title` (String, 决策标题)
  - `status` (Enum: "proposed", "accepted", "deprecated", "superseded")
  - `context` (Text, 背景与上下文)
  - `decision` (Text, 决策内容)
  - `consequences` (Text, 带来的影响与后果)

#### `Contract` (接口契约)
- **语义**：API 契约 (OpenAPI / gRPC Protobuf / JSON Schema)。
- **字段**：
  - `id` (UUID, Primary Key)
  - `protocol` (Enum: "HTTP_REST", "GRPC", "WEBSOCKET")
  - `endpoint` (String, 如 "/api/v1/auth/login")
  - `request_schema` (JSON)
  - `response_schema` (JSON)

---

### 2.3 质量与可靠性域 (Quality & Reliability Domain)

#### `TestSuite` / `TestCase` / `TestRun`
- **语义**：测试套件、具体测试用例及其运行结果实例。
- **字段**：
  - `TestCase.steps` (Text), `TestCase.expected_output` (Text)
  - `TestRun.outcome` (Enum: "PASS", "FAIL", "SKIP", "ERROR")
  - `TestRun.duration_ms` (Integer)

#### `Bug` (缺陷/故障)
- **语义**：在开发、测试或运行阶段产生的具体异常问题。
- **字段**：
  - `id` (UUID, Primary Key)
  - `title` (String, 缺陷概述)
  - `stack_trace` (Text, 堆栈信息)
  - `root_cause` (Text, 根因分析)
  - `severity` (Enum: "blocker", "critical", "major", "minor")

#### `GateCheck` / `ComplianceViolation`
- **语义**：质量门禁检查与合规/安全违规项。

---

### 2.4 智能体认知核心 (Agent Cognition Domain)

#### `Steering` (引导 / 约束干预)
- **语义**：挂载在节点上的**显式约束指令**。Agent 在执行对应节点前必须读取并遵守。
- **字段**：
  - `id` (UUID, Primary Key)
  - `guideline` (Text, 引导指令，如 "数据库查询必须强制走只读从库")
  - `level` (Enum: "MANDATORY_HARD", "ADVISORY_SOFT")
  - `active` (Boolean, 是否生效)

#### `Reflection` (自省 / 经验沉淀)
- **语义**：Agent 在执行遇挫、测试失败或代码评审后生成的**自我反思节点**。
- **字段**：
  - `id` (UUID, Primary Key)
  - `trigger_event` (Text, 触发事件，如 "Task-012 执行时报空指针异常")
  - `lesson_learned` (Text, 总结出的经验教训)
  - `corrective_strategy` (Text, 下次遇到同类问题的应对策略)

---

## 3. 核心关联关系与谓词表 (Graph Relations / Edge Schema)

| 关系谓词 (Relation) | 起始节点 (Source) | 目标节点 (Target) | 拓扑语义 (Semantics) |
| :--- | :--- | :--- | :--- |
| `HAS_IDEA` | `Project` | `Idea` | 项目孵化的初始想法 |
| `HAS_FEATURE` | `Project` | `Feature` | 项目包含的功能特性 |
| `FORMALIZED_BY` | `Feature` | `Spec` | 特性由设计规范形式化定义 |
| `DECOMPOSES_TO` | `Spec` | `Plan` | 规范拆解为实施计划 |
| `BREAKS_DOWN_INTO` | `Plan` | `Task` | 计划拆分为具体执行任务 |
| `DEFINES_SCHEMA` | `Plan` | `DataModel` | 计划中确立的数据模型 |
| `RECORDS_DECISION` | `Plan` | `ADR` | 计划中产生的架构决策 |
| `ESTABLISHES_CONTRACT` | `Plan` | `Contract` | 计划绑定的接口契约 |
| `PRODUCES_BUG` | `Task` | `Bug` | 任务执行过程中产生的缺陷 |
| `REPRODUCED_BY` | `Bug` | `TestCase` | 复现该 Bug 的测试用例 |
| `VERIFIED_BY` | `UserStory` | `TestSuite` | 验证用户故事的测试套件 |
| `EXECUTED_IN` | `TestCase` | `TestRun` | 测试用例在某次运行中执行 |
| `GOVERNED_BY` | `*` (Any Node) | `Steering` | 节点受该引导规则约束 |
| `CRITIQUED_BY` | `*` (Any Node) | `Reflection` | 节点挂载自省反思经验 |
| `TRIGGERS_BUILD` | `JenkinsJob` | `JenkinsBuild` | 流水线触发具体构建 |
| `DETECTS_VIOLATION` | `GateCheck` | `ComplianceViolation` | 门禁检查发现合规违规 |
