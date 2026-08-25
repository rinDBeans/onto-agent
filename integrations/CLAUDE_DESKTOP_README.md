# 🖥️ Claude Desktop 接入说明（配合 `claude_desktop_config.json`）

> `claude_desktop_config.json` 是纯 JSON，不能包含注释。本文件作为配套说明，
> 给出各平台的配置文件绝对路径、绝对路径示例与验证方法。

## 1. 配置文件位置（绝对路径）

| 平台 | Claude Desktop 配置路径 |
| :--- | :--- |
| Windows | `C:\Users\<YOUR_USERNAME>\AppData\Roaming\Claude\claude_desktop_config.json`（也可在资源管理器输入 `%APPDATA%\Claude\claude_desktop_config.json`） |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` |

如果文件不存在，请创建对应目录和文件。

## 2. 最小配置

将 [`claude_desktop_config.json`](./claude_desktop_config.json) 的内容合并到上表中的配置文件中：

```json
{
  "mcpServers": {
    "onto-agent": {
      "command": "python",
      "args": ["-m", "onto_agent.mcp"]
    }
  }
}
```

## 3. 绝对路径示例（`python` 不在 PATH 时）

如果 `python` 命令不在系统 PATH 中，或你有多个 Python 环境，请把 `command`
替换为 Python 解释器的绝对路径。示例：

```json
{
  "mcpServers": {
    "onto-agent": {
      "command": "C:\Users\<YOUR_USERNAME>\AppData\Local\Programs\Python\Python311\python.exe",
      "args": ["-m", "onto_agent.mcp"]
    }
  }
}
```

macOS / Linux 示例（通过 `which python` 或 `which python3` 查询实际路径）：

```json
{
  "mcpServers": {
    "onto-agent": {
      "command": "/Users/<YOUR_USERNAME>/miniconda3/envs/onto-agent/bin/python",
      "args": ["-m", "onto_agent.mcp"]
    }
  }
}
```

> 说明：`python -m onto_agent.mcp` 默认以 **stdio** 模式启动，这是 Claude Desktop
> 官方推荐的本地 MCP Server 通信方式。启动前请确认 `onto-agent` 已安装
> （仓库根目录执行 `pip install -e .`，或 `pip install onto-agent`）。

## 4. 验证方法

1. 保存配置后，**完全退出并重启 Claude Desktop**。
2. 打开 Claude Desktop 的 MCP / 连接设置页，确认 `onto-agent` 的**状态指示灯为绿色**。
3. 在对话中让 Claude 列出工具，应能看到 7 个 `onto_*` 工具：
   `onto_create_entity`、`onto_link_entities`、`onto_get_task_context`、
   `onto_record_reflection`、`onto_add_steering`、`onto_trace_lineage`、
   `onto_execute_cypher`。

> 若状态灯为红色或黄灯，请用绝对路径启动 Python 复测：
> `C:\Users\<YOUR_USERNAME>\...\python.exe -m onto_agent.mcp`，确认 MCP Server
> 能正常启动且无 import error。
