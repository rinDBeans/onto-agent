# OntoAgent Ticket-05 旗舰级端到端自愈演练 — 运行日志

- **运行时间**：`2026-08-24T21:40:28+08:00`
- **执行命令**：`ONTO_DB_PATH=<tmp>/kuzu.db python examples/e2e_self_healing_demo.py`
- **数据库路径**：`C:\Users\Zs\AppData\Local\Temp\tmp.VE5R4ell7A\kuzu.db`（本次使用临时库，避免污染项目默认 `.onto_data/kuzu.db`）
- **运行结果**：✅ 成功跑完 Act I–V，退出码 `0`
- **总耗时**：`1.24s`（< 15s 验收阈值）

---

## 1. 节点 / 关系统计

| 指标 | 数值 |
| :-- | --: |
| 节点总数 | 23 |
| 关系总数 | 21 |

### 分类统计

| 节点类别 | 数量 | 节点类别 | 数量 |
| :-- | --: | :-- | --: |
| Project | 1 | Bug | 1 |
| Idea | 1 | Reflection | 1 |
| Feature | 1 | Steering | 1 |
| Spec | 1 | GateCheck | 5 |
| UserStory | 1 | Task | 2 |
| AcceptanceScenario | 1 | TestCase | 2 |
| Plan | 1 | TestRun | 2 |
| Contract | 1 | | |
| DataModel | 1 | | |

> GateCheck 共 5 个：`Spec_Ready` 两次（先阻断后放行）、`Plan_Ready` 一次、`Task_Verify` 两次（Task 1 失败 / Task 2 通过）。

---

## 2. 五幕结果

### Act I — 需求提炼与规范门禁：通过

- 创建链路：`Project → Idea`、`Project → Feature → Spec → UserStory`。
- 初始故意不创建 `AcceptanceScenario`。
- 第 1 次 `SteeringEngine.check_gate("Spec_Ready", spec_id)`：
  - `passed = false`
  - 原因：`UserStory` 缺少 `AcceptanceScenario`
  - 返回 `violating_story_ids` 与 `blocked_action = "Plan 生成已被阻止"`，符合 SPEC 5.1。
- 补齐 `AcceptanceScenario`（`given/when/then` 安全审计场景）后第 2 次检查：
  - `passed = true`
  - 门禁放行，允许生成 `Plan`。

### Act II — 架构设计与约束注入：通过

- 创建 `Plan`（目标包含外部 API 调用）、`Contract: POST /auth/login`、`DataModel: User`。
- 建立关系：`Spec -[:DECOMPOSES_TO]-> Plan`、`Plan -[:ESTABLISHES_CONTRACT]-> Contract`、`Plan -[:DEFINES_SCHEMA]-> DataModel`。
- 注入 `Steering`：
  - `guideline = "必须使用 Argon2 密码散列，严禁使用 MD5/SHA1"`
  - `level = MANDATORY_HARD`，`active = true`
  - 关系：`Plan -[:GOVERNED_BY]-> Steering`
- `SteeringEngine.get_active_steerings(plan_id)` 查询到 1 条 active Steering。
- 追加验证 `GateCheck_Plan_Ready`：`passed = true`（Plan 已显式声明 1 个 Contract）。

### Act III — 模拟编码缺陷与因果反思：通过

- 创建 `Task 1: 实现密码校验逻辑`、`TestCase: 密码散列安全审计`、`TestRun: FAIL`。
- 关系：`Plan -[:BREAKS_DOWN_INTO]-> Task 1`、`Task 1 -[:GOVERNED_BY]-> Steering`、`Task 1 -[:VALIDATED_BY]-> TestCase`、`TestCase -[:EXECUTED_IN]-> TestRun(FAIL)`。
- `SteeringEngine.check_gate("Task_Verify", task1_id)` 返回：
  - `passed = false`
  - 自动生成 `bug_id` 与 `reflection_id`
- 自动建立图关系：
  - `(Task 1)-[:PRODUCES_BUG]->(Bug)`
  - `(Task 1)-[:CRITIQUED_BY]->(Reflection)`
  - `(Bug)-[:CRITIQUED_BY]->(Reflection)`
- 脚本将引擎生成的 Reflection 细化为业务教训：
  - `lesson_learned = "遗漏 Argon2 约束，导致安全审计失败"`
- `Task 1` 状态更新为 `failed`。

### Act IV — 经验传承与自愈成功：通过

- 创建 `Task 2: 重构密码重置逻辑`。
- 关系：`Plan -[:BREAKS_DOWN_INTO]-> Task 2`、`Task 2 -[:GOVERNED_BY]-> Steering`、`Task 2 -[:CRITIQUED_BY]-> Reflection 1`（经验传承挂载）。
- `ContextSubgraphExtractor.extract(task2_id)` 成功召回：
  - `active_steerings` 中包含 Argon2 硬约束；
  - `reflections` 中包含 Task 1 的 Argon2 教训；
  - Markdown 上下文中出现 `必须使用 Argon2 密码散列，严禁使用 MD5/SHA1` 与 `遗漏 Argon2 约束，导致安全审计失败`。
- 模拟 Agent 感知约束后采用 Argon2id，创建 `TestRun: PASS`。
- `SteeringEngine.check_gate("Task_Verify", task2_id)`：
  - `passed = true`
  - 返回 `passing_test_run_id`
- `Task 2` 状态更新为 `success`，自愈闭环完成。

### Act V — 3D 拓扑可视化检验：通过

- 节点总数：23；关系总数：21。
- 数据确认落盘到 `ONTO_DB_PATH` 指向的 Kùzu 数据库。
- 看板访问地址：`http://127.0.0.1:8000`。

---

## 3. 幂等性验证

重复执行同一命令时，脚本读取数据库同目录的 `ticket05_demo_manifest.json`，先 `DETACH DELETE` 上一轮 23 个演示节点，再重建全新拓扑。二次运行节点/关系统计仍为 23 / 21，无主键冲突、无重复数据。

---

## 4. 看板查看指引

> 已用 `dashboard/api_server.py` 的 FastAPI TestClient 验证：`/api/health` 返回
> `dataSource = live_kuzu`，`/api/topology` 返回 23 个节点、21 条边，演示实体
> 可被看板完整读取。

1. 确认 Demo 数据已落盘（默认 `.onto_data/kuzu.db`，或脚本输出的 `ONTO_DB_PATH` 路径）。
2. 启动看板：

   ```bash
   python dashboard/api_server.py
   ```

3. 浏览器打开 `http://127.0.0.1:8000`。

### 建议观察链路

- 在 3D 星系图中筛选 `Project/Feature/Spec`，沿橙红→翠绿链路看到 `Spec → Plan → Task` 的分解关系。
- 筛选 `Bug/Reflection/Steering`，可看到 `Task 1` 产生的绯红 `Bug` 节点，以及紫色 `Steering`/`Reflection` 节点。
- 点击 `Task 2`，观察其同时连接 `GOVERNED_BY`（Steering）与 `CRITIQUED_BY`（Reflection），这是自愈成功的图形化证据。
- 对比 `Task 1` 的 `FAIL` TestRun 与 `Task 2` 的 `PASS` TestRun，验证「失败 → 反思 → 传承 → 自愈」闭环。
