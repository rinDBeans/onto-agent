# 🔄 04. 智能体认知与反思流工作规范 (Agent Cognitive & Workflow Spec)

> 本文档规范了 AI Coding Agent 如何利用 OntoAgent 的本体图谱，在整个开发生命周期中实现「规划 $\rightarrow$ 引导执行 $\rightarrow$ 门禁检查 $\rightarrow$ 故障反思 $\rightarrow$ 跨会话进化」的认知自闭环。

---

## 1. 认知工作流全景状态机 (Cognitive Lifecycle State Machine)

```mermaid
stateDiagram-v2
    [*] --> Inception: 用户提出 Idea / 业务需求
    
    state Inception {
        IdeaFormulation: 提炼 Idea 为 Feature
        SpecDrafting: 撰写 Spec 规范全文
        Clarification: 补充 ClarifyQuestion 消除歧义
        IdeaFormulation --> SpecDrafting
        SpecDrafting --> Clarification
    }

    Inception --> ArchitecturalPlanning: Spec 评审通过 (GateCheck)

    state ArchitecturalPlanning {
        DecomposePlan: 拟定 Plan 目标
        DesignDataModel: 确立 DataModel 模型
        EstablishContract: 制定 Contract 接口契约
        RecordADR: 沉淀 ADR 架构决策
        SplitTasks: 拆解为原子 Task 集合
        DecomposePlan --> DesignDataModel
        DesignDataModel --> EstablishContract
        EstablishContract --> RecordADR
        RecordADR --> SplitTasks
    }

    ArchitecturalPlanning --> TaskExecutionLoop: 进入任务执行循环

    state TaskExecutionLoop {
        FetchContext: 调用 `onto_get_task_context` 提取子图
        InjectSteering: 动态装载关联 Steering 硬约束
        ExecuteCoding: Agent 编写/修改代码
        RunTests: 执行 TestCase 产生 TestRun
        
        FetchContext --> InjectSteering
        InjectSteering --> ExecuteCoding
        ExecuteCoding --> RunTests
    }

    state FailureResolution {
        CreateBug: 生成 Bug 实体关联 Task
        LineageTrace: 逆向追溯 Spec 与 ADR 缺陷
        GenerateReflection: 总结 Reflection 经验沉淀入图
        UpgradeSteering: 将高频错误转化为长期 Steering
        CreateBug --> LineageTrace
        LineageTrace --> GenerateReflection
        GenerateReflection --> UpgradeSteering
    }

    RunTests --> FailureResolution: 测试失败 / 报错
    FailureResolution --> TaskExecutionLoop: 重新执行修复任务
    
    RunTests --> GateCheckEvaluation: 测试通过
    
    state GateCheckEvaluation {
        CheckCompliance: 扫描 ComplianceViolation
        ArchiveStep: 生成 ArchiveReport
    }
    
    GateCheckEvaluation --> [*]: 全链路验收完成
```

---

## 2. 核心工作机制详解 (Detailed Mechanisms)

### 2.1 规划期：本体驱动的结构化拆解 (Ontology-Driven Decomposition)
- **避免直接“暴力写代码”**：Agent 接收复杂任务后，强制经过 `Spec -> Plan -> DataModel/Contract -> Task` 的本体生成链。
- **契约先行 (Contract-First)**：在生成 `Task` 前，必须在图中建立 `Contract` 节点。后续编写前端代码和后端代码的 Agent 将同时绑定相同的 `Contract`，保证接口一致性。

---

### 2.2 执行期：子图精准投喂与 Steering 引导 (Precision Context & Steering Injection)
- **传统 RAG 的问题**：通过 Embedding 搜索出零散的代码片段，丢失了依赖关系。
- **OntoAgent 解决方案**：
  - 当 Agent 开始执行 `task_id` 时，系统自动执行 Cypher 检索出围绕该 Task 的 2-Hop 核心子图：
  ```cypher
  MATCH (t:Task {id: $task_id})<-[:BREAKS_DOWN_INTO]-(p:Plan)<-[:DECOMPOSES_TO]-(s:Spec)
  OPTIONAL MATCH (p)-[:ESTABLISHES_CONTRACT]->(c:Contract)
  OPTIONAL MATCH (p)-[:DEFINES_SCHEMA]->(dm:DataModel)
  OPTIONAL MATCH (t)-[:GOVERNED_BY]->(st:Steering {active: true})
  OPTIONAL MATCH (t)-[:CRITIQUED_BY]->(r:Reflection)
  RETURN t, s, c, dm, st, r
  ```
  - **动态 Prompt 注入**：将上述节点按优先级拼装为结构化 Prompt 注入 Agent 的 System/Context 提示词中。

---

### 2.3 异常期：自省反思与根因归因 (Reflection & Causal Attribution)
- **自动触发条件**：
  1. 执行 `pytest` / `npm test` 等测试套件失败时；
  2. 产生语法错误、数据库异常或接口契约不匹配时；
  3. 用户在交互中显式指出 Agent 理解偏差时。
- **自省三步法**：
  1. **描述表象与根因**：记录 `trigger_event` 与 `root_cause`。
  2. **提炼避坑经验**：输出简明扼要的 `lesson_learned`。
  3. **升级为硬约束 (Steering)**：如果该教训具有通用性（例如“操作 MongoDB 必须显式处理超时”），系统自动生成一个关联全局或模块的 `Steering` 节点，使后续任务和其他 Agent 永久免疫此类错误。
