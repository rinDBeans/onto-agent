# 🎫 Ticket-02: Unified CLI & Static Asset Wheel Packaging (统一命令行与静态资源分发)

- **Label**: `wayfinder:task`
- **Parent**: [`docs/WAYFINDER_MAP.md`](../WAYFINDER_MAP.md)
- **Status**: `RESOLVED` (已验收通过)
- **Assignee**: `Downstream Agent (dsh)`
- **Completed At**: `2026-08-24`

---

## 📋 验收决议与结果记录 (Resolution Summary)

1. **统一命令行入口**：
   - 交付 `src/onto_agent/cli.py`，完整实现 `init`, `mcp`, `dashboard`, `seed` 四大子命令；
   - `onto-agent dashboard --open` 实现了挂载 `dashboard/dist` 并自动在浏览器唤起 3D 星系看板。
2. **包分发与静态资源包含**：
   - `pyproject.toml` 成功注册 entry point `onto-agent = "onto_agent.cli:main"`，并配置 setuptools package_data 将静态产物打入发布包；
   - 提供 `get_static_dir()` 并通过测试验证。
3. **测试验证**：
   - `tests/test_cli.py` 10 项单元测试全部通过。
