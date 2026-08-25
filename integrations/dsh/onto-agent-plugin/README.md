# @onto-agent/dsh-plugin

OntoAgent 的 DSH 原生插件（不是 Skill，而是 Cordis/DHS 插件）。

安装后会在 DSH 中注册三个原生工具：

- `onto_get_blast_radius`
- `onto_check_architecture_compliance`
- `onto_get_smart_context`

## 安装

在仓库根目录执行：

```bash
dsh plugin --profile web add ./integrations/dsh/onto-agent-plugin
```

`dsh plugin` 会：

1. 把该目录安装到 profile 的 `node_modules`
2. 因为 `package.json` 声明了 `dsh.bundle.patch`
3. 自动把它加入 `dsh.profile.bundles`
4. 下次启动 DSH 时自动加载 `onto-agent` 插件行

## 前置条件

- DSH 已安装
- 当前环境可执行 `python`，且能 `import onto_agent`
- 推荐在仓库内先 `pip install -e .`，或确保 `PYTHONPATH=src` 可用

## 工具说明

| 工具 | 参数 | 说明 |
| :--- | :--- | :--- |
| `onto_get_blast_radius` | `file_path`, `workspace?` | 返回直接/间接调用者、依赖、API 契约、必跑测试 |
| `onto_check_architecture_compliance` | `strict?`, `workspace?` | 循环 import、跨层调用、未测试核心类 |
| `onto_get_smart_context` | `query_or_symbol`, `workspace?` | 返回定义、调用、依赖、文档的 Markdown 上下文 |

所有工具通过调用 OntoAgent Python CLI 获取真实 AST 扫描结果。
