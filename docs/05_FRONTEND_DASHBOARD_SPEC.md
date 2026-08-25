# 🎨 05. 前端可视化与看板设计规范 (Frontend & Dashboard Spec)

> 本文档详细规范了 OntoAgent 交互式 Web 可视化看板的设计与实现细节，100% 还原与落地参考图中的 **「分层 Schema 架构视图（图 1）」** 与 **「3D/2D 实例星系视图（图 2）」**。

---

## 1. 技术栈选型 (Technology Stack)

- **前端核心框架**：`React 18+` / `Next.js` (App Router) + `TypeScript`
- **样式与组件库**：`Tailwind CSS` + `shadcn/ui` / `Lucide React` (暗色科技感主题 `#0B0D13`)
- **图可视化引擎**：
  - **Schema 分层视图（图1）**：`@xyflow/react` (ReactFlow) + `dagre`（层次化 DAG 自动布局算法）
  - **实例星系视图（图2）**：`3d-force-graph` / `react-force-graph-3d` (基于 Three.js / WebGL 的高性能力导向图引擎)
- **前后端通信**：`FastAPI` + `REST` + `WebSockets`（支持图谱实时变更推送）

---

## 2. 视图一：分层本体架构图 (Layered Schema View - 复刻图 1)

### 2.1 界面布局与交互设计
- **顶部操作栏 (Header Bar)**：
  - **布局模式切换按钮**：`[Force]`（力导向模式）/ `[Layered]`（分层 DAG 模式，默认激活）。
  - **缩放与居中**：Zoom In / Out / Fit View。
- **画布主体 (Canvas)**：
  - 采用深黑色/暗夜紫背景 (`#0C0E14`)。
  - 节点根据领域进行**语义色彩编码**：
    - 🔴 **需求/业务域** (`Project`, `Idea`, `Feature`, `Spec`, `UserStory`)：橙红色系 (`#FF5722` / `#E64A19`)
    - 🟢 **架构与任务域** (`Plan`, `Task`, `DataModel`, `ADR`, `Contract`)：翡翠绿系 (`#00E676` / `#00C853`)
    - 🔵 **测试与 CI 域** (`TestSuite`, `TestCase`, `TestRun`, `JenkinsJob`)：天蓝/宝蓝系 (`#2979FF` / `#0288D1`)
    - 🟣 **智能体认知域** (`Steering`, `Reflection`)：紫罗兰色虚线胶囊 (`#D500F9`，带发光与虚线边框)
    - ⚠️ **风险与告警域** (`Bug`, `ComplianceViolation`)：警示绯红 (`#FF1744`)

### 2.2 节点自定义卡片样式 (Node Custom Component)
- 胶囊/圆角矩形设计：左侧为实体小图标（Lucide Icon），中间为类名文本，右侧显示当前类在数据库中的实时实例计数 Badge。

---

## 3. 视图二：本体实例星系图 (Instance Galaxy View - 复刻图 2)

```
+------------------------+---------------------------------------------------+
| Ontologies / Instances |                                                   |
+------------------------+                                                   |
| [LABEL THRESHOLD]      |                                                   |
| 20 degree              |                   . .  .   .                      |
|                        |                 . . : : * . .                     |
| [FORCE PARAMS]         |               . . : * * * * : .                   |
| Link Distance: [ 200 ] |              . . * * * 🟢 * * . .                  |
| Repulsion:     [-600 ] |             . : * 🔴 🟡 🔵 🟢 * : .               |
|                        |              . . * * 🔵 🟡 * * . .                |
| [CLASS FILTER]         |               . . : * * * * : .                   |
| [All]  [None]          |                 . . : : * . .                     |
| [x] 🔴 Acceptance...   |                   . .  .   .                      |
| [x] 🟢 ADR             |                                                   |
| [x] 🔴 AnalysisReport  |                                                   |
| [x] 🔵 AntdComponent   |                                                   |
| [x] 🔴 Bug             |                                                   |
| [x] 🔵 Contract        |                                                   |
| [x] 🟢 DataModel       |                                                   |
| [x] 🟣 Reflection      |                                                   |
| [x] 🟣 Steering        |                                                   |
+------------------------+---------------------------------------------------+
```

### 3.1 左侧控制侧边栏 (Control Sidebar)
1. **面包屑导航**：`Ontologies / Instances`
2. **标签阈值 (LABEL THRESHOLD)**：
   - 输入框设定度数阈值（如 `20 degree`），仅当实体的连接边数超过阈值时才在 3D 空间中悬浮渲染文字标签，防止万级节点时文字重叠遮挡。
3. **力学参数调节 (FORCE PARAMS)**：
   - `Link Distance`：控制关系边的基础距离滑动条（默认 `200`）。
   - `Repulsion`：节点排斥力滑动条（默认 `-600`）。
4. **类别过滤器 (CLASS FILTER)**：
   - 包含 `[All]`（全选）与 `[None]`（清空）快捷按钮。
   - 按照图1的全部 Class 提供复选框，每个类前带有对应颜色的实心圆点。勾选/取消勾选可秒级动态显示/隐藏 3D 场景中的对应粒子群。

### 3.2 3D 画布与交互能力 (Canvas Interactions)
- **空间粒子分布**：
  - 核心枢纽节点（如 `Spec`、`Plan`）具有更高的连接度和质量（Mass），自动聚集在星系中央（金黄色/高亮绿）。
  - 周边任务、执行日志、消息实例围绕核心形成螺旋状或球状星系分布。
- **点击交互 (Node Click)**：
  - 点击任意粒子，摄像机平滑聚焦飞越至该节点。
  - 右侧滑出 **「实体属性与因果详情面板 (Entity Drawer)」**，展示该实体的 JSON 全字段、关联的上游 Spec、执行该任务产生的代码 Diff、关联的 Bug 与 Reflection 反思记录。
- **关联高亮 (Hover Highlighting)**：
  - 鼠标悬停在某个节点上时，场景中除其 1-Hop / 2-Hop 关联路径外的其余无关节点自动半透明化（Fade Out），高亮展示当前因果调用链。
