# 🔌 OntoAgent IDE Agent 接入模板汇总（Integrations）

本目录提供主流 IDE Agent / MCP 客户端的开箱即用接入模板，用于把 OntoAgent
MCP Server 注册为外部 AI 助手可调用的工具源。所有 stdio 模板均使用命令
`python -m onto_agent.mcp`（默认 stdio 传输），符合 Cursor / Claude Desktop /
Windsurf 的 MCP 客户端规范。

## 📁 文件清单

| 文件 | 用途 | 目标客户端 |
| :--- | :--- | :--- |
| [`cursor_mcp.json`](./cursor_mcp.json) | Cursor 原生 MCP 接入配置 | Cursor IDE |
| [`claude_desktop_config.json`](./claude_desktop_config.json) | Claude Desktop 配置模板 | Claude Desktop |
| [`CLAUDE_DESKTOP_README.md`](./CLAUDE_DESKTOP_README.md) | Claude Desktop 配套说明（含配置绝对路径与 Python 绝对路径示例） | Claude Desktop |
| [`windsurf_mcp.json`](./windsurf_mcp.json) | Windsurf MCP 接入模板 | Windsurf Editor |
| [`antigravity_rules.md`](./antigravity_rules.md) | AGENTS.md / GEMINI.md 规则片段 | Antigravity Agent |
| [`dsh/README.md`](./dsh/README.md) | DSH/Cordis 原生插件接入说明 | DSH (DeepSeek Harness) |

## 🧰 前置条件

1. Python 3.10+。
2. 已安装 `onto-agent`：
   ```bash
   # 在仓库根目录执行（开发模式）
   pip install -e .
   # 或安装已发布版本
   pip install onto-agent
   ```
3. 默认数据库为本地 `.onto_data/kuzu.db`；首次启动 MCP Server 时会自动初始化。

## ✅ 接入步骤

### 1. Cursor IDE

**项目级接入（推荐，配置随仓库生效）**

1. 在项目根目录创建 `.cursor/` 目录（若不存在）。
2. 将 `integrations/cursor_mcp.json` 复制为 `.cursor/mcp.json`：
   ```bash
   mkdir -p .cursor
   cp integrations/cursor_mcp.json .cursor/mcp.json
   ```
3. 打开 Cursor 的 `Settings → MCP / Tools`，确认 `onto-agent` 已启用。
4. 重启 Cursor（或刷新 MCP 列表）。

**全局接入**

将同一份 JSON 内容合并到 `~/.cursor/mcp.json`（用户级配置）。

### 2. Claude Desktop

1. 阅读 [`CLAUDE_DESKTOP_README.md`](./CLAUDE_DESKTOP_README.md)，确定本机
   `claude_desktop_config.json` 的绝对路径。
2. 将 [`claude_desktop_config.json`](./claude_desktop_config.json) 的内容合并到
   上述配置文件（若已有其他 MCP Server，并入 `mcpServers` 对象即可）。
3. **完全退出并重启 Claude Desktop**（不是刷新窗口，是 Quit 后重开）。
4. 打开设置页确认 `onto-agent` 状态灯为绿色。

### 3. Windsurf Editor

Windsurf 读取项目级 `.windsurf/mcp_config.json` 或全局
`~/.codeium/windsurf/mcp_config.json`（不同版本路径可能略有差异，请以
Windsurf 官方文档最新说明为准）。

1. 在项目根目录创建 `.windsurf/` 目录（若不存在）。
2. 复制模板：
   ```bash
   mkdir -p .windsurf
   cp integrations/windsurf_mcp.json .windsurf/mcp_config.json
   ```
   （全局接入则把内容合并到 `~/.codeium/windsurf/mcp_config.json`。）
3. 重启 Windsurf，在 MCP / 工具设置中确认 `onto-agent` 已连接。

### 4. Antigravity Agent

Antigravity 通过 `AGENTS.md` 或 `GEMINI.md` 规则文件识别项目约束：

1. 将 [`antigravity_rules.md`](./antigravity_rules.md) 的全部内容追加到仓库根
   目录的 `AGENTS.md` 或 `GEMINI.md`。
2. 也可以只粘贴该文件中的规则正文，作为 Antigravity Agent 的项目规则
   （Project Rules / System Prompt）使用。
3. 确保 Antigravity 中已启用 OntoAgent MCP Server（如 Antigravity 支持
   `mcpServers` 配置，可复用 `cursor_mcp.json` 的内容）。

## 🧪 验证方法（所有客户端通用）

1. **重启客户端**（Claude Desktop 需要完全退出后重开；Cursor / Windsurf 刷新
   MCP 列表或重启 IDE）。
2. 打开客户端的 MCP / 工具设置页，确认 `onto-agent` 的**状态指示灯变绿**或显示
   `connected`。
3. 在对话中让 Agent 列出可用工具，应能看到 **10 大工具**：

   | # | 工具名 | 用途 |
   | :- | :--- | :--- |
   | 1 | `onto_create_entity` | 创建本体实体节点 |
   | 2 | `onto_link_entities` | 建立实体关系边 |
   | 3 | `onto_get_task_context` | 获取 Task 的规范、契约、Steering 与反思上下文 |
   | 4 | `onto_record_reflection` | 沉淀测试失败/错误自省经验 |
   | 5 | `onto_add_steering` | 挂载硬性或建议性约束 |
   | 6 | `onto_trace_lineage` | 全链路因果溯源 |
   | 7 | `onto_execute_cypher` | 执行底层 Cypher 查询 |
   | 8 | `onto_get_blast_radius` | 获取文件/符号的爆炸半径与必跑测试 |
   | 9 | `onto_check_architecture_compliance` | 检查循环 import、跨层调用与未测试核心类 |
   | 10 | `onto_get_smart_context` | 获取重构前的高信噪比图谱上下文 |

4. 冒烟测试（可选）：在对话中让 Agent 调用：

   ```text
   onto_execute_cypher(cypher_query="MATCH (n) RETURN count(n) AS node_count")
   ```

   若能返回 `records` 且不报错，说明 MCP Server 与图存储链路正常。

## 🔁 SSE / HTTP 模式（可选）

stdio 模式适合本地客户端自动拉起子进程。如果需要远程或共享接入，可手动启动
SSE 模式：

```bash
python -m onto_agent.mcp --transport sse --host 127.0.0.1 --port 8000
```

然后在支持 HTTP/SSE 的客户端中，把配置项改为：

```json
{
  "mcpServers": {
    "onto-agent": {
      "url": "http://127.0.0.1:8000/sse"
    }
  }
}
```

> 使用 `url` 接入时无需 `command` / `args` 字段。

## 🔗 相关文档

- [Agent 行为协议与 Prompt 守则](../docs/AGENT_BEHAVIOR_PROTOCOL.md)
- [MCP 工具与 Python SDK 接口规范](../docs/03_MCP_AND_SDK_API.md)
- [智能体认知与反思流工作规范](../docs/04_AGENT_COGNITIVE_WORKFLOW.md)
- [根 README 快速接入章节](../README.md)
