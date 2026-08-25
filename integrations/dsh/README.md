# DSH 插件接入说明

OntoAgent 已按 DSH（DeepSeek Harness）Cordis 插件规范封装为原生插件：

```text
integrations/dsh/onto-agent-plugin/
├── package.json        # 声明 dsh.bundle.patch
├── cordis.patch.yml    # 注入 onto-agent 插件行
├── lib/index.js        # 注册 DSH 原生工具
└── README.md
```

## 安装

在仓库根目录执行：

```bash
dsh plugin --profile web add ./integrations/dsh/onto-agent-plugin
```

`dsh plugin` 会：

1. 初始化/使用指定 profile
2. 把本地插件安装到 profile 的 `node_modules`
3. 识别 `package.json` 中的 `dsh.bundle.patch`
4. 自动把 `@onto-agent/dsh-plugin` 加入 `dsh.profile.bundles`
5. 下次启动 DSH 时自动加载插件

## 插件注册的原生工具

| 工具 | 参数 | 说明 |
| :--- | :--- | :--- |
| `onto_get_blast_radius` | `file_path`, `workspace?` | 返回直接/间接调用者、下游依赖、API 契约、必跑测试 |
| `onto_check_architecture_compliance` | `strict?`, `workspace?` | 循环 import、跨层调用、未测试核心类 |
| `onto_get_smart_context` | `query_or_symbol`, `workspace?` | 返回定义、调用、依赖、文档的 Markdown 上下文 |

## 插件配置

可在 profile 的 `cordis.patch.yml` 中覆盖：

```yaml
- id: onto-agent
  name: '@onto-agent/dsh-plugin'
  config:
    pythonBin: python
    workspace: C:/path/to/your/repo
    pythonPath: C:/path/to/Onto-agent/src
```

- `pythonBin`：Python 可执行文件，默认 `python`
- `workspace`：默认扫描目录，默认使用 DSH 当前工作目录
- `pythonPath`：如果需要从源码树直接运行，可指向 `src` 目录

## 前置条件

- DSH 已安装
- 当前环境可执行 `python`
- Python 侧能 `import onto_agent`
  - 推荐 `pip install -e .`
  - 或通过 `pythonPath` 指向仓库 `src`

## 与 MCP / REST 的关系

DSH 插件直接调用 OntoAgent Python CLI，和 MCP / REST 共用同一套 `ArchitectureGuard` 引擎。
