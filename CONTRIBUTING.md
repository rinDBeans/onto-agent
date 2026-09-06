# Contributing to OntoAgent

感谢你参与 OntoAgent 的建设。本项目是一套面向工程落地与学习实践的现代 RAG（检索增强生成）全链路系统，欢迎提交 Bug 修复、分块与检索算法优化、智能体流转节点改进与教学实验案例。

## 开发环境搭建

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 安装核心依赖与开发测试依赖
pip install -r requirements.txt
pip install -e .
```

## 代码与工程规范

- **Python 3.10+**：代码遵循 PEP 8 风格与静态类型标注。
- **跨平台路径兼容**：严禁硬编码绝对路径或使用字符串拼接路径，必须使用 `pathlib.Path` 确保在 Windows、macOS 与 Linux 环境下一致。
- **编码处理**：在涉及终端交互或控制台打印中文/表情字符时，统一进行 UTF-8 编码容错处理。
- **模块解耦**：摄入（Ingestion）、存储（Storage）、检索（Retrieval）、智能体图（Graph）与终端界面（CLI）保持严格的层次解耦，便于独立测试与替换底层组件。

## 本地测试与验证

在提交代码前，请确保全量测试与教程脚本运行正常：

```bash
# 运行单元测试套件
python -m pytest tests/test_rag.py -v

# 验证实战教程脚本
python tutorials/01_naive_rag.py
python tutorials/03_hybrid_retrieval_rrf.py
python tutorials/04_self_rag_langgraph.py
```

## 提交规范 (Conventional Commits)

提交信息建议遵循业界标准：
- `feat: ...`：新增功能或算法（如新的检索器、切分策略）
- `fix: ...`：修复已知缺陷
- `docs: ...`：完善文档或教程说明
- `test: ...`：补充或修改测试用例
- `refactor: ...`：重构内部逻辑
