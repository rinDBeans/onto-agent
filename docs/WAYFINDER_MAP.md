# 🗺️ Wayfinder Map: OntoAgent 全生命周期交付与生态演进

> **Canonical Artifact**: `wayfinder:map`  
> **Status**: `ALL_FRONTIER_TICKETS_RESOLVED`  
> **Tracker Mode**: `local-markdown` (`docs/WAYFINDER_MAP.md` + `docs/tickets/`)

---

## 🎯 Destination (终局目标)

将 **OntoAgent** 打造为**工业级、开箱即用、具备自进化认知能力的软件工程图结构工作记忆引擎与开源生态**：
1. **真实数据双向流转**：实现 Web 看板（分层图 + 3D 星系图）与底层真实 KùzuDB / MCP 运行状态的无缝实时同步与自动轮询。
2. **零配置 CLI 与分发**：支持 `pip install onto-agent` 后的 `onto-agent init/mcp/dashboard/seed` 单命令体验。
3. **IDE 与 Multi-Agent 开发者生态**：打通 Cursor / Claude Desktop / Windsurf / Antigravity 的 MCP 接入与高阶 Python SDK（`OntoClient`）。
4. **旗舰级 E2E 自愈演示**：提供端到端「需求拆解 $\rightarrow$ 门禁阻断 $\rightarrow$ 异常反思 $\rightarrow$ 经验沉淀再次引导」的标杆工作流脚本。

---

## 📝 Notes (领域背景与执行偏好)

- **核心领域**: AI Coding Agents, Software Engineering Ontology, Graph RAG, MCP (Model Context Protocol), 3D WebGL Visualization.
- **开发与决策原则**: 
  - **Plan, don't do**（规划清晰，分工明确，验收严格）。
  - **内嵌零外部依赖优先**（KùzuDB + SQLite 零守护进程为主）。
  - **全链路因果严密**（实体与关系严格符合 `SPEC.md` TBox 约束）。

---

## 🚦 Decisions so far (已验收并关闭的工单索引)

- [x] [Ticket-01: Live Storage Pipeline for Dashboard](docs/tickets/TICKET_01_LIVE_STORAGE_PIPELINE.md): 完成 `api_server.py` 动态探测真实 `.onto_data/kuzu.db` 模式与 Mock 降级模式，实现前端 3 秒版本差分无感自动刷新。
- [x] [Ticket-02: Unified CLI & Static Wheel Packaging](docs/tickets/TICKET_02_UNIFIED_CLI_PACKAGING.md): 完成 `src/onto_agent/cli.py` (init, mcp, dashboard, seed) 统一入口，前端静态产物打包配置与 10 项 CLI 自动化单元测试。
- [x] [Ticket-03: IDE Agent Integration Adapter Protocols](docs/tickets/TICKET_03_IDE_AGENT_INTEGRATION.md): 交付 Cursor, Claude Desktop, Windsurf 配置文件模板、Antigravity 规则片段与规范文档 `docs/AGENT_BEHAVIOR_PROTOCOL.md`。
- [x] [Ticket-04: High-Level Fluent Python SDK Design](docs/tickets/TICKET_04_PYTHON_SDK_CLIENT.md): 交付 `OntoClient` 与 `AsyncOntoClient`，支持基于 TaskSession 上下文管理器的自动门禁与反思沉淀。
- [x] [Ticket-05: Flagship E2E Self-Healing Demo Scenario](docs/tickets/TICKET_05_FLAGSHIP_E2E_DEMO.md): 交付 5 幕式全自动化自愈演练脚本 `examples/e2e_self_healing_demo.py`（需求 $\rightarrow$ 门禁 $\rightarrow$ 散列漏洞 $\rightarrow$ 因果反思 $\rightarrow$ 自愈验证）。
- [x] [Ticket-06: High-End Cyber-Obsidian UI/UX & Layout Revolution](docs/tickets/TICKET_06_UI_UX_AESTHETICS_REVOLUTION.md): 全面重构看板视觉与排版，实现赛博深空玻璃拟态、树状分层本体卡片、1200 颗星空粒子 3D 星系星图与多 Tab 因果检视抽屉。
- [x] [Ticket-07: Cosmic Nebula Engine, 2D/3D Dual-Projection & Multi-Project Context Lineage](docs/tickets/TICKET_07_COSMIC_NEBULA_2D_3D_PROJECT_CONTEXT.md): 交付 3500+ 多光谱自转彩色星云粒子、一键 2D 平面/3D 宇宙投影无缝切换、以及全局项目上下文与溯源面包屑。
- [x] [Ticket-08: Photorealistic Luminous Crystal Shaders & Celestial Energy Orbs](docs/tickets/TICKET_08_PHOTOREALISTIC_CRYSTAL_ORBS.md): 彻底重构 3D 节点球体为高定发光光子水晶（MeshPhysicalMaterial + Clearcoat + Emissive Core）、外层能量光晕气层（Aura Halo）与行星引力环（Energy Rings），搭配三点式电影级 PBR 冷暖对比布光。

---

## 🧪 全量自动化测试报告 (Test Matrix Verification)

- **Test Framework**: `pytest`
- **Total Tests**: `37 passed in 11.80s`
  - `tests/test_cli.py`: 10 passed
  - `tests/test_dashboard_api.py`: 3 passed
  - `tests/test_mcp.py`: 9 passed
  - `tests/test_sdk_client.py`: 5 passed
  - `tests/test_storage.py`: 10 passed
- **Frontend Build**: `npm run build` (TypeScript + Vite) 编译通过零错误。

---

## 🌫️ Not yet specified (下一阶段生态演进 / Fog of War)

- **跨仓库多 Agent 协同图合并与冲突消解**：团队级多 Agent 协作时的分布式图同步机制。
- **动态 Graph-RAG Token 加权剪枝**：当超大工程 2-Hop 子图突破大模型窗口时的智能拓扑压缩。
- **可视化 Cypher 交互推演器**：允许开发者在 Web 3D 星系图上圈选节点直接生成因果回溯报告。
