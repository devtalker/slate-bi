---
status: accepted
---

# SQL 安全与行级权限下沉至 AST 内层包裹与 DB 只读兜底

绝不通过 Prompt 约束模型“不要越权”，也不信任 LLM 生成的 `WHERE` 条件或使用正则表达式过滤 SQL（易被 `OR 1=1`、CTE、子查询、`UNION` 和注释绕过）。我们决定采用 4 层纵深防御：SSO/认证身份在服务端构造不可变 `RequestContext` 且对 Agent 不可见；统一 SQL 网关通过 AST 解析（如 `sqlglot`）对物理表做**内层子查询包裹**强制注入行级权限，解析失败一律 Fail-Closed 拒绝；数据库层配置最小只读账号与资源熔断；全链路记录审计日志并建立红队回归测试。

## Consequences

- 看板 `Dataset` 与 AI 问数 SQL 共用同一套 AST 内层子查询包裹逻辑，不再保留 `bi-platform` 原设想的外层 `WHERE` 拼接方案。
- **已知限制（已核实）**：`sqlglot` **原生不支持达梦 DM8 与星环 Inceptor**（仅能基于 `oracle` / `hive` / `spark` 等方言近似解析或自定义 Dialect）。在 `Fail-Closed` 策略下，未覆盖的方言边缘语法会被直接拒绝。
- **PoC 前置要求**：动工前必须用真实业务中最复杂的 20~30 条 SQL 实测解析成功率与内层包裹后的执行计划/耗时，并在 CI 中维护方言回归用例；同时需明确动态注释模板（`/*% if ... %*/`）渲染、数组参数展开与 AST 包裹的执行顺序。
