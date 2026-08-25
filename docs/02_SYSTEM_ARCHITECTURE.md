# 🏗️ 02. 系统架构与模块设计 (System Architecture Specification)

> 本文档详细描述 OntoAgent 的分层技术架构、核心组件交互时序、图数据库适配层设计以及子图抽取算法。

---

## 1. 分层架构全景 (Layered Architecture)

```
+-------------------------------------------------------------------------+
|                  1. 客户端与接入层 (Client & Agent Layer)                  |
|   - Cursor / Windsurf IDE (MCP Client)                                  |
|   - Claude Desktop / Antigravity / Cline                                |
|   - LangGraph / AutoGen / 自研 Multi-Agent 编排框架                        |
|   - 开发者 CLI (`onto-agent`) & Web 可视化看板                           |
+-------------------------------------------------------------------------+
                                    │
                                    ▼ (JSON-RPC 2.0 / REST / WebSockets)
+-------------------------------------------------------------------------+
|                 2. 协议与交互接口层 (Protocol & Interface Layer)           |
|   - MCP Server (Model Context Protocol: Tools / Resources / Prompts)    |
|   - Python SDK (`onto_agent.client.OntoClient`)                         |
|   - FastAPI Server (Web API & 实时拓扑推流)                              |
+-------------------------------------------------------------------------+
                                    │
                                    ▼
+-------------------------------------------------------------------------+
|                 3. 核心认知与图谱引擎 (Core Cognitive Engine)              |
|   ┌─────────────────────────────────────────────────────────────────┐   |
|   │ 🔹 TBox Schema Registry: 本体模型注册表与元数据校验器              │   |
|   │ 🔹 ABox Graph Manager: 实例生命周期与 CRUD 操作调度               │   |
|   │ 🔹 Subgraph Extractor: 基于拓扑权重的 Agent 上下文子图抽取器       │   |
|   │ 🔹 Steering Injector: 前置约束动态匹配与 Prompt 增强               │   |
|   │ 🔹 Reflection Engine: 故障归因分析与跨会话反思自省闭环             │   |
|   │ 🔹 Lineage Tracer: 全链路端到端因果回溯器 (Idea -> Code -> Bug)   │   |
|   └─────────────────────────────────────────────────────────────────┘   |
+-------------------------------------------------------------------------+
                                    │
                                    ▼ (统一 GraphStore 接口)
+-------------------------------------------------------------------------+
|                 4. 存储与图引擎适配层 (Storage & Graph Adapters)           |
|   ┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────┐  |
|   │   Kùzu Graph Engine  │  │    Neo4j Adapter     │  │ SQLite State │  |
|   │  (Default Embedded)  │  │  (Remote Enterprise) │  │  (Meta/KV)   │  |
|   └──────────────────────┘  └──────────────────────┘  └──────────────┘  |
+-------------------------------------------------------------------------+
```

---

## 2. 核心模块详解 (Core Components)

### 2.1 TBox Schema Registry (本体元模型注册表)
- **职责**：管理图1中的实体类型与边关系。
- **机制**：
  - 基于 Python `pydantic` 与 `dataclasses` 构建严格的类型定义。
  - 启动时自动在底层图引擎中注册节点表（Node Tables）和关系表（Rel Tables）。
  - 支持通过 YAML 插件扩展自定义实体（如定制化的 `FeishuAuth`、`SecurityScan` 等）。

### 2.2 ABox Graph Manager (实例图谱管理器)
- **职责**：处理实体实例（节点）与关联（边）的高性能创建、更新、删除与查询。
- **事务与并发**：
  - 采用乐观并发控制（OCC）或行级锁机制，保证多个 Agent 并行执行 Task 时图数据的一致性。

### 2.3 Subgraph Extractor (精准子图上下文抽取器 / Graph RAG)
- **核心算法**：Agent 执行任何任务时，绝不能把整个图谱全部序列化塞给 LLM，必须进行**按需精准抽取**。
- **抽取逻辑**：
  1. **定位中心锚点**：指定当前操作的实体（例如 `target_task_id`）。
  2. **有向拓扑扩散 ($k$-Hop)**：
     - **向上追溯 (Ancestors)**：沿着 `BREAKS_DOWN_INTO`、`DECOMPOSES_TO` 检索绑定的 `Plan`、`Spec` 和 `UserStory`。
     - **横向约束 (Constraints)**：检索挂载在相关节点上的所有 `Steering` 节点和关联的 `Contract` / `DataModel`。
     - **历史教训 (Historical Reflections)**：检索相似 `Task` 或相同模块历史上记录的 `Reflection` 节点。
  3. **Markdown / JSON 格式化序列化**：将提取的高密度子图转化为 LLM 友好、高信噪比的提示块。

### 2.4 Steering Injector & Reflection Engine
- **Steering Injector**：在 Agent 发起动作前，强制注入硬约束（Hard Constraints）与软建议（Soft Guidelines）。
- **Reflection Engine**：当捕获到 `Bug` 产生或 `TestRun` 失败事件时，触发结构化反思模版生成，自动连线到对应实体。

---

## 3. 图存储适配器设计 (Storage Adapter Interface)

系统采用典型的**适配器模式 (Adapter Pattern)**，隔离上层业务与底层数据库实现：

```python
# 抽象存储接口规范
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

class BaseGraphStorage(ABC):
    @abstractmethod
    async def initialize(self) -> None:
        """初始化数据库连接与 Schema 预置"""
        pass

    @abstractmethod
    async def create_node(self, class_name: str, properties: Dict[str, Any]) -> str:
        """创建本体实例节点，返回 node_id"""
        pass

    @abstractmethod
    async def create_relation(self, source_id: str, rel_type: str, target_id: str, properties: Optional[Dict[str, Any]] = None) -> None:
        """创建实例之间的关系边"""
        pass

    @abstractmethod
    async def execute_cypher(self, cypher_query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """执行通用 Cypher 图查询语句"""
        pass

    @abstractmethod
    async def get_subgraph(self, root_id: str, max_depth: int = 2, allowed_rel_types: Optional[List[str]] = None) -> Dict[str, Any]:
        """获取以 root_id 为中心的拓扑子图数据"""
        pass
```

### 为什么默认选型 Kùzu (Embedded Property Graph)？
1. **零外部运维依赖**：纯 C++ 底层、单文件嵌入式运行，用户只需 `pip install kuzu`，无需本地跑 Docker 或配置服务端口。
2. **原生 Cypher 语言支持**：完全兼容 openCypher 查询语法，开发与迁移成本极低。
3. **极高单机性能**：针对分析型图查询与拓扑遍历进行了列式存储与向量化执行优化，毫秒级完成多跳子图检索。

---

## 4. 数据流动全生命周期时序 (End-to-End Sequence)

```mermaid
sequenceDiagram
    autonumber
    actor Dev as 开发者 / 业务输入
    participant Agent as AI Coding Agent
    participant MCP as OntoAgent MCP Server
    participant Engine as Core Engine
    participant Graph as Kùzu Graph Store

    Dev->>Agent: 提出需求: "实现用户短信验证码登录"
    Agent->>MCP: call tool: `create_feature_and_spec`
    MCP->>Engine: 解析本体类型，构建 Feature & Spec 节点
    Engine->>Graph: 写入 Feature, Spec 节点与关联边
    
    Agent->>MCP: call tool: `decompose_plan_and_tasks`
    MCP->>Engine: 拆解为 Plan, DataModel, Contract, Tasks
    Engine->>Graph: 写入对应节点并建立拓扑链条
    
    loop 执行各个 Task
        Agent->>MCP: call tool: `get_task_context(task_id)`
        MCP->>Engine: 提取 Subgraph (Spec + Contract + Steering)
        Engine->>Graph: 执行 Cypher 多跳查询
        Graph-->>Engine: 返回关联子图
        Engine-->>MCP: 格式化为高信噪比 Context Prompt
        MCP-->>Agent: 返回任务上下文
        
        Agent->>Agent: 编写代码并运行测试
        
        alt 测试失败 / 产生 Bug
            Agent->>MCP: call tool: `record_bug_and_reflect`
            MCP->>Engine: 创建 Bug 节点并生成 Reflection 经验
            Engine->>Graph: 关联 Task -> Bug, 挂载 Reflection
        else 测试通过
            Agent->>MCP: call tool: `complete_task(task_id)`
            Engine->>Graph: 更新 Task 状态为 success
        end
    end
```
