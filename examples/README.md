# OntoAgent Ticket-05 旗舰级端到端自愈演练 Demo

单条命令即可复现 OntoAgent 的「事前 Steering 引导 → 任务执行 → 门禁 GateCheck 校验 → 异常 Reflection 反思 → 知识自愈」完整闭环。

## 1. 一键复现

```bash
python examples/e2e_self_healing_demo.py
```

脚本默认把图谱写入项目根目录的 `.onto_data/kuzu.db`，运行结束后数据保留，可直接供 3D 看板读取。

如需临时换库（避免污染默认数据）：

```bash
ONTO_DB_PATH=/tmp/ontoagent_demo/kuzu.db python examples/e2e_self_healing_demo.py
```

> 环境变量优先级：`ONTO_DB_PATH` > `ONTO_AGENT_DB_PATH` > `<项目根>/.onto_data/kuzu.db`。
> 该优先级与 `dashboard/api_server.py` 保持一致，确保脚本与看板读取同一份数据。

## 2. 前置依赖

- Python >= 3.10
- 核心依赖（见 `requirements.txt` / `pyproject.toml`）：
  - `kuzu>=0.11.0`
  - `pydantic>=2.10`
- 脚本不依赖 `rich`；终端彩色输出使用标准 ANSI 转义。`NO_COLOR=1` 可关闭颜色。
- 如需启动 3D 看板，额外安装：
  - `fastapi>=0.110`
  - `uvicorn>=0.29`

```bash
pip install -e .            # 或 pip install -r requirements.txt
pip install fastapi uvicorn # 仅看板需要
```

## 3. 五幕剧情速览

| Act | 剧情 | 关键结果 |
| :-- | :-- | :-- |
| I | 创建 Project → Idea → Feature → Spec → UserStory，先不创建 AcceptanceScenario | `GateCheck_Spec_Ready` 第一次被阻断，补齐验收场景后放行 |
| II | 创建 Plan → Contract(`POST /auth/login`) → DataModel(`User`)，注入 `MANDATORY_HARD` Steering | `get_active_steerings` 可查询到 Argon2 硬约束；`Plan_Ready` 通过 |
| III | Task 1 实现密码校验逻辑，模拟使用 MD5/SHA1 导致 TestRun `FAIL` | `GateCheck_Task_Verify` 失败，引擎自动建立 `(Task)-[:PRODUCES_BUG]->(Bug)` 与 `(Task/Bug)-[:CRITIQUED_BY]->(Reflection)` |
| IV | Task 2 重构密码重置逻辑，子图上下文召回前置 Steering 与 Reflection | Agent 采用 Argon2id，TestRun `PASS`，`GateCheck_Task_Verify` 通过 |
| V | 节点/关系统计与落盘确认 | 数据写入 Kùzu，看板地址 `http://127.0.0.1:8000` |

## 4. 与看板联动

1. 先运行一次 Demo，确保图谱已落盘：

   ```bash
   python examples/e2e_self_healing_demo.py
   ```

2. 启动看板 API：

   ```bash
   python dashboard/api_server.py
   ```

3. 浏览器打开 <http://127.0.0.1:8000>，即可在 3D 星系图上看到本轮演示拓扑。

### 观察要点

- **分类筛选**：按节点类别过滤，重点观察 `Spec → Plan → Task → TestCase → TestRun` 主链路，以及 `Steering`/`Reflection`/`Bug` 的紫色/绯红节点。
- **因果链路**：点击 `Bug` 节点可反向看到 `Task 1`，点击 `Reflection` 可看到它同时被 `Task 1` 和 `Bug` 批判；点击 `Task 2` 可看到它同时受 `Steering` 与前置 `Reflection` 约束。
- **自愈闭环**：`Task 2` 的 `TestRun` 为 `PASS`，与 `Task 1` 的 `FAIL` 形成对照，是「失败反思 → 经验传承 → 自愈成功」的可视化证据。
- **分层着色**：`Spec/Feature` 橙红、`Plan/Task` 翠绿、`DataModel/Contract` 青绿、`TestCase/TestRun` 宝蓝、`Bug` 绯红、`Steering/Reflection` 紫罗兰。

## 5. 幂等行为

脚本会在数据库同目录维护 `ticket05_demo_manifest.json`。再次运行时：

1. 读取上一轮清单；
2. `DETACH DELETE` 清理上一轮创建的全部演示实体；
3. 重建全新拓扑。

因此重复运行不会出现主键冲突或演示数据翻倍；旧数据会先被清空，新数据保留给看板。

## 6. Live Workspace Agent Demo

另附一个实时工作台演示脚本，模拟 AI Agent 在本仓库工作区中逐步创建 Feature/Spec/Plan/Contract/Task/Steering，并实时写入 KùzuDB：

```bash
ONTO_DB_PATH=/tmp/ontoagent_live/kuzu.db python examples/live_workspace_agent_demo.py
```

运行后可在 `http://127.0.0.1:8000` 的 3D 星系图中看到新增的 6 个节点 / 5 条边自动出现（配合 Ticket-01 的 3 秒轮询）。
