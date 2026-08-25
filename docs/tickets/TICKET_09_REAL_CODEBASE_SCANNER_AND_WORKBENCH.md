# 🎫 Ticket-09: Production Codebase Ingestion Engine & Interactive Agent Workbench (真实代码库扫描引擎与用户交互工作台)

- **Label**: `wayfinder:prototype`
- **Parent**: [`docs/WAYFINDER_MAP.md`](../WAYFINDER_MAP.md)
- **Status**: `RESOLVED` (Production Delivery Verified)
- **Assignee**: `Master Architect (Antigravity)`

---

## 📌 背景与核心诉求 (Context & User Demand)

用户反馈：
> `"我不要这个什么电商的demo，我需要一个能真实运行的面向用户的可用"`

### 深度剖析
用户明确要求剥离任何模拟的示例数据（如电商认证 demo），使 OntoAgent 成为一个**真正能够针对用户本地真实代码库（包括当前 `Onto-agent` 自身或任意 GitHub 工程）进行真实分析、真实建模、真实任务指派与架构门禁审计的可用产品级系统**。

---

## 🎯 改造目标与技术规范 (Technical Specification)

### 1. 真实代码库 AST 拓扑扫描与建模引擎 (`src/onto_agent/engine/codebase_scanner.py`)
构建生产级代码库解析器，支持对任意真实工程路径进行深度解析：
- **项目元数据 (Project Entity)**：解析 `pyproject.toml` / `package.json`，提取真实项目名、版本与依赖；
- **真实数据模型 (DataModel Entities)**：通过 Python `ast` 解析提取代码中真实的 Class 实体（如 `KuzuGraphStorage`, `OntoClient`, `SteeringEngine`, `TaskSession` 等）；
- **真实 API 接口契约 (Contract Entities)**：自动扫描 FastAPI / Flask / Express 路由（如 `@app.get('/api/topology')`, `@app.post('/api/schema')` 等）；
- **真实测试用例 (TestCase Entities)**：自动发现并提取 `tests/test_*.py` 真实测试集；
- **真实文档与架构决策 (ADR / Spec Entities)**：扫描 `docs/` 下的实际设计文档；
- **拓扑关系自动化连线**：建立 `Project -> DataModel`、`Project -> Contract`、`Contract -> TestCase` 等真实工程因果拓扑并持久化到 KùzuDB。

### 2. 后端真实工作台 API 体系 (`dashboard/api_server.py`)
- `POST /api/workbench/scan`：接收 `directory_path`（支持当前工作区或用户自定义路径），一键扫描并清空旧 demo，注入真实代码库拓扑；
- `POST /api/workbench/create_task`：接收真实用户需求（Title、Goal、Target Files），自动生成真实 Spec $\rightarrow$ Plan $\rightarrow$ Task 拓扑；
- `POST /api/workbench/run_gatecheck`：对真实代码库运行规则门禁评估；
- `GET /api/workbench/export_prompt`：基于真实 Task 提取 2-hop 上下游因果上下文，生成可直接粘贴到 Cursor / Claude 的高信噪比 Prompt。

### 3. 前端真实用户交互工作台 (`dashboard/src/components/AgentWorkbenchModal.tsx` & `App.tsx`)
- 顶栏常驻 **`[ ⚡ Agent Workbench / 真实工程工作台 ]`** 快捷入口；
- 提供一键 **“扫描当前工作区真实工程”** 按钮与自定义路径输入；
- 提供用户即时需求输入框、门禁自检面板与 Cursor 注入 Prompt 一键复制。
