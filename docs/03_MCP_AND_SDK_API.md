# 🔌 03. MCP 工具与 Python SDK 接口规范 (API & Tool Specifications)

> 本文档为下游工程实现提供详细的 **MCP (Model Context Protocol) Tools** 协议定义与 **Python SDK** 接口签名规范。

---

## 1. MCP Tools 规范 (Model Context Protocol Specifications)

OntoAgent 作为标准 MCP Server 运行时，对外暴露以下原子化工具：

### 1.1 `onto_create_entity` (创建本体实例节点)

- **功能**：在本体图谱中创建一个指定类别的实体节点。
- **Schema 定义**：
```json
{
  "name": "onto_create_entity",
  "description": "在软件工程本体图谱中创建一个新的实体节点（如 Spec, Task, DataModel, Bug 等）",
  "inputSchema": {
    "type": "object",
    "properties": {
      "class_name": {
        "type": "string",
        "enum": [
          "Project", "Idea", "Feature", "Spec", "Plan", "Task", "DataModel",
          "ADR", "Contract", "Checklist", "ChecklistItem", "UserStory",
          "AcceptanceScenario", "TestSuite", "TestCase", "TestRun", "Bug",
          "GateCheck", "ComplianceViolation", "Steering", "Reflection"
        ],
        "description": "本体概念类型名称"
      },
      "properties": {
        "type": "object",
        "description": "该实体的属性键值对（根据实体类型字段填充）"
      }
    },
    "required": ["class_name", "properties"]
  }
}
```
- **输出返回**：
```json
{
  "success": true,
  "node_id": "task_8f9c1b3e-7a24-4e2a-8451-93e876543210",
  "class_name": "Task",
  "created_at": "2026-08-24T18:00:00Z"
}
```

---

### 1.2 `onto_link_entities` (连接两个实体建立关系边)

- **功能**：在两个已存在的实体节点之间建立符合 TBox 规范的有向关系。
- **Schema 定义**：
```json
{
  "name": "onto_link_entities",
  "description": "在两个本体实体之间建立符合领域规范的关系边",
  "inputSchema": {
    "type": "object",
    "properties": {
      "source_id": {
        "type": "string",
        "description": "起始实体节点 ID"
      },
      "relation_type": {
        "type": "string",
        "enum": [
          "HAS_IDEA", "HAS_FEATURE", "FORMALIZED_BY", "DECOMPOSES_TO",
          "BREAKS_DOWN_INTO", "DEFINES_SCHEMA", "RECORDS_DECISION",
          "ESTABLISHES_CONTRACT", "PRODUCES_BUG", "REPRODUCED_BY",
          "VERIFIED_BY", "EXECUTED_IN", "GOVERNED_BY", "CRITIQUED_BY"
        ],
        "description": "关系谓词类型"
      },
      "target_id": {
        "type": "string",
        "description": "目标实体节点 ID"
      },
      "properties": {
        "type": "object",
        "description": "边上的附加属性（可选）"
      }
    },
    "required": ["source_id", "relation_type", "target_id"]
  }
}
```

---

### 1.3 `onto_get_task_context` (获取任务的高信噪比上下文子图)

- **功能**：专为 Agent 编码前设计的聚合工具，一键提取该 Task 上游的 Spec、绑定的 Contract/DataModel、生效的 Steering 约束和历史 Reflection 避坑指南。
- **Schema 定义**：
```json
{
  "name": "onto_get_task_context",
  "description": "获取指定 Task 的精准上下文子图，包含上游 Spec、契约接口、硬性约束与历史避坑经验",
  "inputSchema": {
    "type": "object",
    "properties": {
      "task_id": {
        "type": "string",
        "description": "目标 Task 的唯一 ID"
      },
      "include_historical_reflections": {
        "type": "boolean",
        "default": true,
        "description": "是否包含相似模块的历史反思与教训"
      }
    },
    "required": ["task_id"]
  }
}
```
- **输出返回示例**：
```json
{
  "task": {
    "id": "task_102",
    "title": "实现 JWT 认证拦截中间件",
    "action_type": "code_generation",
    "target_files": ["src/middleware/auth.py"]
  },
  "parent_spec": {
    "title": "用户身份认证与鉴权规范 v1.2",
    "core_requirements": "所有 API 请求头必须携带 Authorization: Bearer <token>"
  },
  "bound_contracts": [
    {
      "endpoint": "/api/v1/auth/*",
      "expected_errors": ["401 Unauthorized", "403 Forbidden"]
    }
  ],
  "active_steerings": [
    {
      "level": "MANDATORY_HARD",
      "guideline": "必须在验证签名失败时记录 security log，但禁止泄露签名密钥内容"
    }
  ],
  "relevant_reflections": [
    {
      "lesson": "避免在中间件中进行同步阻塞式数据库查询，应优先从 Redis 缓存获取用户 session"
    }
  ]
}
```

---

### 1.4 `onto_record_reflection` (记录自省反思经验)

- **功能**：当 Agent 遭遇测试用例不通过、产生 Bug 或收到用户纠偏反馈时调用，将教训结构化沉淀入图。
- **Schema 定义**：
```json
{
  "name": "onto_record_reflection",
  "description": "当遇到错误、测试失败或纠偏时，生成反思节点并关联到对应 Task/Bug/Spec",
  "inputSchema": {
    "type": "object",
    "properties": {
      "target_node_id": {
        "type": "string",
        "description": "需要挂载反思的实体 ID（通常为 Task ID 或 Bug ID）"
      },
      "trigger_event": {
        "type": "string",
        "description": "触发自省的具体事件描述（如异常报错、测试失败信息）"
      },
      "root_cause": {
        "type": "string",
        "description": "分析出的核心根因"
      },
      "lesson_learned": {
        "type": "string",
        "description": "经验总结（下次如何避免）"
      },
      "suggested_steering": {
        "type": "string",
        "description": "是否建议转化为长期的 Steering 硬约束规则（可选）"
      }
    },
    "required": ["target_node_id", "trigger_event", "root_cause", "lesson_learned"]
  }
}
```

---

### 1.5 `onto_trace_lineage` (全链路因果追溯)

- **功能**：从任意节点向上追溯根源，或向下追溯影响面（如从 Bug 逆向追溯到 Idea/Spec）。
- **Schema 定义**：
```json
{
  "name": "onto_trace_lineage",
  "description": "从指定实体出发，进行多跳因果全链路溯源或影响面分析",
  "inputSchema": {
    "type": "object",
    "properties": {
      "start_node_id": {
        "type": "string",
        "description": "起始实体节点 ID"
      },
      "direction": {
        "type": "string",
        "enum": ["UPSTREAM_ROOT_CAUSE", "DOWNSTREAM_IMPACT", "BOTH"],
        "default": "UPSTREAM_ROOT_CAUSE",
        "description": "追溯方向：向上追溯根因，或向下分析影响"
      },
      "max_depth": {
        "type": "integer",
        "default": 5,
        "description": "最大图遍历深度"
      }
    },
    "required": ["start_node_id"]
  }
}
```

---

### 1.6 `onto_get_blast_radius` (爆炸半径分析)

- **功能**：输入目标文件路径或类/函数符号，返回修改后可能受影响的上游调用者、间接影响模块、关联 API 契约与必须运行的测试。
- **Schema 定义**：
```json
{
  "name": "onto_get_blast_radius",
  "description": "获取修改某文件或符号后的爆炸半径：直接调用者、间接影响模块、API 契约与必跑测试",
  "inputSchema": {
    "type": "object",
    "properties": {
      "file_path": {
        "type": "string",
        "description": "目标文件相对路径或类/函数/模块符号"
      }
    },
    "required": ["file_path"]
  }
}
```
- **输出返回**：
```json
{
  "found": true,
  "target": {"file_path": "src/onto_agent/engine/codebase_scanner.py"},
  "direct_callers": ["dashboard/api_server.py"],
  "indirect_affected": ["src/onto_agent/engine/__init__.py"],
  "downstream_dependencies": ["src/onto_agent/storage/kuzu_store.py"],
  "api_contracts": [],
  "tests": [{"name": "test_dashboard_api", "file_path": "tests/test_dashboard_api.py"}],
  "test_count": 1
}
```

---

### 1.7 `onto_check_architecture_compliance` (架构合规守卫)

- **功能**：检查当前工作区是否存在循环 import、跨层违规调用或未被测试覆盖的核心类。`strict=True` 时未覆盖核心类也算违规。
- **Schema 定义**：
```json
{
  "name": "onto_check_architecture_compliance",
  "description": "检查当前工作区架构合规性：循环 import、跨层违规调用、未被测试覆盖的核心类",
  "inputSchema": {
    "type": "object",
    "properties": {
      "strict": {
        "type": "boolean",
        "default": true,
        "description": "严格模式：将未测试核心类也计为违规"
      }
    }
  }
}
```
- **输出返回**：
```json
{
  "compliant": false,
  "strict": true,
  "summary": {"files_scanned": 82, "circular_imports": 0, "cross_layer_violations": 2, "total_violations": 4},
  "violations": []
}
```

---

### 1.8 `onto_get_smart_context` (智能代码上下文)

- **功能**：在 AI 生成或重构代码前，提取与符号直接相关的全仓图谱上下文：定义、imports、callers、API 契约、相关测试与文档。
- **Schema 定义**：
```json
{
  "name": "onto_get_smart_context",
  "description": "生成代码重构/生成前的高信噪比全仓图谱上下文（定义、调用、依赖、Spec 文档）",
  "inputSchema": {
    "type": "object",
    "properties": {
      "query_or_symbol": {
        "type": "string",
        "description": "类名、函数名、模块名或文件相对路径"
      }
    },
    "required": ["query_or_symbol"]
  }
}
```
- **输出返回**：
```json
{
  "found": true,
  "query": "ArchitectureGuard",
  "definition": {"file_path": "src/onto_agent/engine/architecture_guard.py", "classes": ["ArchitectureGuard"]},
  "imports": ["src/onto_agent/engine/codebase_scanner.py"],
  "callers": ["src/onto_agent/engine/__init__.py"],
  "api_contracts": [],
  "tests": [],
  "related_docs": [],
  "markdown": "# Smart Context: ArchitectureGuard
..."
}
```

---

## 2. Python SDK 核心接口规范 (Python SDK Specification)

下游工程可直接将 Python SDK 打包为 `onto_agent` 模块：

```python
"""onto_agent.client 接口设计"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel

class OntoClient:
    def __init__(self, db_path: str = "./.onto_data", backend: str = "kuzu"):
        """初始化 OntoClient 连接"""
        ...

    async def create_node(self, class_name: str, properties: Dict[str, Any]) -> str:
        """创建实体节点，返回唯一 UUID"""
        ...

    async def link(self, source_id: str, relation: str, target_id: str, properties: Optional[Dict[str, Any]] = None) -> None:
        """建立关系边"""
        ...

    async def get_task_context(self, task_id: str) -> Dict[str, Any]:
        """获取 Task 关联的结构化子图上下文"""
        ...

    async def add_steering(self, target_id: str, guideline: str, level: str = "MANDATORY_HARD") -> str:
        """为实体挂载引导约束规则"""
        ...

    async def log_reflection(self, target_id: str, trigger: str, root_cause: str, lesson: str) -> str:
        """沉淀反思自省经验"""
        ...

    async def query_cypher(self, cypher: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """执行底层原生 Cypher 查询"""
        ...
```
