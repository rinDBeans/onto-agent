# Contributing to OntoAgent

感谢你参与 OntoAgent 的建设。本项目面向 AI 编程智能体、代码知识图谱与架构治理，欢迎提交 Bug 修复、新能力、Benchmark 用例与文档改进。

## 开发环境

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .[test]
cd dashboard && npm ci
```

## 代码规范

### Python

- 遵循 PEP 8。
- 推荐使用 `black` 与 `flake8`：
  ```bash
  pip install black flake8
  black --check src tests benchmark
  flake8 src tests benchmark
  ```
- 类型标注：Python 3.10+，使用 `from __future__ import annotations`。
- 路径处理：禁止硬编码绝对路径，统一使用 `pathlib.Path`，Windows/Unix 路径均需兼容。

### TypeScript / React

- 使用 ESLint + Prettier 风格（以现有 `dashboard/` 配置为准）。
- 组件与 API Client 类型需完整，禁止 `any` 泛滥。
- 前端构建必须通过：
  ```bash
  cd dashboard
  npm run build
  ```

## 测试

```bash
python -m pytest tests/ -q
python benchmark/run_benchmark.py
```

- 新增功能必须附带测试。
- 修改扫描、图谱或 API 行为时，必须保证 `tests/` 全部通过。
- Benchmark 指标不得发生回退。

## 提交规范

- 使用 Conventional Commits：
  - `feat: ...`
  - `fix: ...`
  - `docs: ...`
  - `test: ...`
  - `benchmark: ...`
- 分支命名建议：`feat/xxx`、`fix/xxx`、`docs/xxx`。
- 提交前运行完整测试与前端构建。

## Pull Request 流程

1. Fork 本仓库并创建功能分支。
2. 本地完成开发与测试。
3. 提交 PR 到 `main`。
4. CI 必须通过：
   - Ubuntu + Windows
   - Python 3.10 / 3.11 / 3.12
   - `pytest tests/`
   - `npm run build`
   - `python benchmark/run_benchmark.py`

## 开源协议

本项目使用 Apache-2.0 许可证。提交代码即表示同意以 Apache-2.0 条款贡献。
