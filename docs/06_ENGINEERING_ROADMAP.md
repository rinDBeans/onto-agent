# 🗺️ 06. 工程实施路线图与 Task Backlog (Downstream Engineering Roadmap)

> 本文档是为**后续负责工程编码的 Agent / 开发者团队**准备的结构化实施路线图。按照模块解耦原则划分为 5 个清晰阶段，并提供直接可用的提示词蓝图（Prompt Blueprints）。

---

## 📅 阶段式里程碑与任务清单 (Milestones & Checklist)

### 📌 Milestone 1: 核心本体模型与嵌入式图存储适配层 (Core & Storage)
- [ ] **Task 1.1**: 使用 `Pydantic V2` 定义完整的 TBox 实体类与枚举（参考 `docs/01_ONTOLOGY_SCHEMA.md`）。
- [ ] **Task 1.2**: 实现 `BaseGraphStorage` 抽象接口与异常定义体系。
- [ ] **Task 1.3**: 基于 `kuzu` 实现 `KuzuGraphStorage` 适配器：
  - [ ] 数据库表的自动初始化与 Schema 迁移脚本；
  - [ ] 节点与边的 CRUD 操作；
  - [ ] 原生 Cypher 查询封装与结果格式化。
- [ ] **Task 1.4**: 编写单元测试（`pytest`），覆盖实体创建、连线建立与多跳 Cypher 查询。

---

### 📌 Milestone 2: 认知引擎与上下文子图抽取器 (Cognitive Engine & Graph RAG)
- [ ] **Task 2.1**: 实现 `ContextSubgraphExtractor`：
  - [ ] 依据 Task ID 自动向上追溯 Spec / Plan，横向检索 Contract / DataModel；
  - [ ] 生成高信噪比、Markdown 格式的 LLM 上下文 Prompt 块。
- [ ] **Task 2.2**: 实现 `SteeringEngine`：
  - [ ] 支持动态注册全局/局部约束规则；
  - [ ] 自动执行前置门禁（GateCheck）拦截校验。
- [ ] **Task 2.3**: 实现 `ReflectionEngine`：
  - [ ] 捕获错误并结构化生成反思记录；
  - [ ] 自动建立 Task -> Bug -> Reflection 归因链路。
- [ ] **Task 2.4**: 实现 `LineageTracer`：
  - [ ] 提供任意节点的上下游全链路因果溯源算法。

---

### 📌 Milestone 3: MCP 协议服务与 Python SDK (MCP Server & SDK)
- [ ] **Task 3.1**: 基于 `mcp` Python 官方库构建 `OntoMCPServer`：
  - [ ] 实现 `onto_create_entity` 工具；
  - [ ] 实现 `onto_link_entities` 工具；
  - [ ] 实现 `onto_get_task_context` 工具；
  - [ ] 实现 `onto_record_reflection` 工具；
  - [ ] 实现 `onto_trace_lineage` 工具。
- [ ] **Task 3.2**: 封装易用的 Python 高阶 SDK `onto_agent.client.OntoClient`。
- [ ] **Task 3.3**: 编写 MCP 集成测试，验证与 Claude Desktop / Cursor 的对接。

---

### 📌 Milestone 4: Web 可视化看板后端与前端 (Dashboard & Visualization)
- [ ] **Task 4.1**: 基于 `FastAPI` 实现图谱数据 REST API 与 WebSocket 拓扑推流端点。
- [ ] **Task 4.2**: 搭建前端工程（Next.js / Vite + React + Tailwind + TypeScript）：
  - [ ] **分层 Schema 视图**：基于 `@xyflow/react` (ReactFlow) + `dagre` 复刻图 1；
  - [ ] **3D 实例星系视图**：基于 `3d-force-graph` / `react-force-graph-3d` 复刻图 2；
  - [ ] 实现左侧 `LABEL THRESHOLD`、`FORCE PARAMS` 与 `CLASS FILTER` 动态联动；
  - [ ] 实现节点点击滑出属性抽屉（Entity Drawer）。

---

### 📌 Milestone 5: CLI 命令行工具与端到端演示示例 (CLI & End-to-End Demo)
- [ ] **Task 5.1**: 基于 `typer` 或 `click` 实现 CLI 统一入口 `onto-agent`：
  - [ ] `onto-agent init` (初始化本地项目图谱数据库)；
  - [ ] `onto-agent mcp-server` (启动 MCP 服务)；
  - [ ] `onto-agent dashboard` (启动 Web 可视化看板并自动打开浏览器)。
- [ ] **Task 5.2**: 编写完整的 Demo 场景剧本（模拟一个 Agent 从需求提炼、架构拆解到遇 Bug 反思自愈的全过程）。

---

## 🤖 后续分发给工程 Agent 的 Prompt 指引 (Agent Dispatch Prompts)

如果您在其他 Agent 中开展实际编码工程，可直接复制以下 Prompt 启动：

### 🎯 启动 Phase 1 编码任务的 Prompt 模板：
```text
你是一个资深 Python 架构师。请阅读当前仓库中的 docs/01_ONTOLOGY_SCHEMA.md 和 docs/02_SYSTEM_ARCHITECTURE.md。
你的任务是启动 Phase 1（核心本体模型与嵌入式图存储适配层）的编码工作：
1. 在 src/onto_agent/models/ 目录下，使用 Pydantic V2 定义完整的 TBox 实体类和枚举类型。
2. 在 src/onto_agent/storage/ 目录下，定义 BaseGraphStorage 抽象接口，并使用 kuzu 库实现 KuzuGraphStorage 适配器。
3. 确保支持本体表格初始化、实体与关系的增删改查以及 openCypher 查询。
4. 编写 tests/test_storage.py 进行单元测试验证。
```

### 🎯 启动 Phase 3 MCP Server 编码任务的 Prompt 模板：
```text
你是一个 AI 系统集成工程师。请阅读 docs/03_MCP_AND_SDK_API.md。
你的任务是实现 OntoAgent 的 MCP (Model Context Protocol) Server：
1. 在 src/onto_agent/mcp/ 目录下，使用官方 mcp SDK 实现 MCP Server。
2. 暴露 onto_create_entity, onto_link_entities, onto_get_task_context, onto_record_reflection, onto_trace_lineage 等工具。
3. 确保能通过 stdio 或 SSE 模式被 Cursor / Claude 等 MCP Client 正常调用。
```
