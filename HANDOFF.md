# 项目交接文档（HANDOFF）

> **更新时间**：2026-12-25  
> **项目名称**：**SlateBI**（`devtalker/slate-bi`）  
> **当前阶段**：架构设计与 PoC 1 验证已完成，**正式进入阶段一编码**。

---

## 1. 项目定位

统一数据应用平台（`bi-platform`）：以 **Data Gateway（统一数据与安全网关）** 和 **分析主题（Subject）** 为核心，聚焦：
1. **轻量 BI 看板**：替代 SmartBI 拖拉拽画布与宏脚本，采用 `iframe + bi-sdk.js` + 锁定版本本地模板。
2. **AI 问数**：基于 `pi-ai` + `pi-agent-core` 的受控 ReAct 循环，禁用原生编码工具，仅开放受控业务 Tools。

> 注：数据填报与审批（`Form` / `Writeback`）不作为核心能力强调，亦不纳入 MVP，保留为后续按需扩展。

---

## 2. 仓库文档索引

| 文件 | 说明 |
|---|---|
| [CONTEXT.md](./CONTEXT.md) | 统一领域术语表（Subject / Dataset / Semantic Model / VQR / Form / DialectAdapter / SQL Guardrail 等） |
| [architecture-design.md](./architecture-design.md) | 初版方案（轻量级 BI 报表与填报背景、痛点、`dashboard.yaml` 示例） |
| [docs/unified-architecture.md](./docs/unified-architecture.md) | **当前主文档**：合并后架构蓝图、DB Schema 草案、V1 收敛决策、PoC 前置验证清单、分阶段路线 |
| [docs/adr/0001-hybrid-pi-agent-over-bi-workflow.md](./docs/adr/0001-hybrid-pi-agent-over-bi-workflow.md) | 选用 Pi Agent 混合式架构替代 Smartbi 静态 Workflow |
| [docs/adr/0002-semantic-as-code-yaml.md](./docs/adr/0002-semantic-as-code-yaml.md) | DB 版本化 JSON/YAML Schema + 面向非研发的轻量 Web 管理 UI |
| [docs/adr/0003-ast-subquery-wrap-guardrail.md](./docs/adr/0003-ast-subquery-wrap-guardrail.md) | AST 内层子查询包裹守卫（已补充 `sqlglot` 方言限制与 PoC 要求） |
| [docs/adr/0004-v1-no-sandbox-multi-datasource.md](./docs/adr/0004-v1-no-sandbox-multi-datasource.md) | V1 无计算沙箱、聚焦 1~2 种数据源、暂不考虑多模型切换 |
| [docs/adr/0005-merge-bi-and-ai-ask-data-gateway.md](./docs/adr/0005-merge-bi-and-ai-ask-data-gateway.md) | 合并 BI 与 AI 问数至统一架构与 Data Gateway |
| [docs/adr/0006-post-for-dataset-query-apis.md](./docs/adr/0006-post-for-dataset-query-apis.md) | 数据集查询、批量查询与导出接口统一使用 POST + JSON Body |

---

## 3. 已确认的 V1 收敛边界

经过架构审查后，V1 已按务实内网场景收敛，以下决策已写入文档：

* **定位与前端安全**：纯内网、仅实名制内部员工可开发看板。不按公网 SaaS 标准做极端隔离（不做一看板一独立域名）。支持 `pages` 子域或同源部署，但**必须**具备：
  * 统一本地前端模板、锁死组件版本、尽量避免使用外部 CDN/资源；
  * 上线前基础静态规则检查（拦截裸 `fetch`/`axios`、`window.parent`、无防抖轮询）；
  * 若后续涉及强隔离要求，主站 Cookie 保持 Host-Only（不设为 `.company.com`），改用 `postMessage` 代理或看板级短时受限 Token。
* **数据源范围**：保留 `DialectAdapter` 接口抽象，但 **V1 前期仅聚焦 1~2 种实际目标数据源**，不盲目扩展多方言。
* **模型切换**：**V1 暂不考虑多模型无缝切换**，不背负不必要的跨模型适配包袱。
* **填报目标表**：由用户/数据团队决策配置；但网关侧**必须**兜底单批最大行数上限、审批回调幂等键（防重复写入）以及失败重试/告警。
* **计算沙箱**：V1 不引入 `run_python` 与 K8s 计算沙箱，仅保留确定性模板导出与 `export_sql_to_excel`。
* **不可妥协的后端底线**：无论前端是否内部人开发，只要内部角色存在数据范围差异，**行级权限、只读账号、单查询超时、最大返回行数与并发限流**必须 100% 落在服务端 `Data Gateway`。

---

## 4. 已核实的关键技术风险

1. **`sqlglot` 方言限制**：原生不支持**达梦 DM8** 与**星环 Inceptor**（仅能用 `oracle` / `hive` / `spark` 近似解析或开发 Custom Dialect）。在 `Fail-Closed` 策略下存在误杀合法 SQL 的风险；且文档中的动态注释语法 `/*% if ... %*/` 与 `${p_xxx}` 不能直接被 `sqlglot` 解析，需要明确“模板渲染 → 参数展开 → AST 校验与包裹”的执行顺序。
2. **Holodesk `MERGE INTO` 限制**：分布式列存表存在表级/分区级写排他锁与小文件碎片问题；用 `SELECT ... UNION ALL SELECT ...` 构造 `USING` 源表在行数较大时易触发 SQL 长度限制或 OOM。高频并发填报建议优先落在 OLTP 关系型库。
3. **AI 问数底座缺口**：`pi-agent-core` 是极简本地编码 Agent，用于企业级 Web 后端需自补多租户会话持久化、并发锁、Token 配额限流、审计与评测（Eval）。

---

## 5. 动工前 PoC 前置验证清单

编码前优先完成以下 3 项硬验证：

- [x] **SQL 方言与 AST 守卫兼容性**：已用 4 个分析主题共 50 条真实业务查询实测 `sqlglot`（`oracle` 方言），预处理后解析与内层子查询包裹通过率达 **50/50 (100%)**。
- [x] **V1 数据源与后端栈拍板**：锁定 **Python 3.12（FastAPI）+ `sqlglot` + 官方 `mcp` SDK**；MVP 目标数据源锁定为 **达梦 DM8** 与 **星环 Inceptor**（保留 `DialectAdapter` 抽象与本地 SQLite 用于单测/开源演示）。

---

## 6. 推荐实施顺序

不要同时铺开 `gateway` + `ai-engine` + `admin-web` + `ask-web` 四条线，按以下顺序推进：

1. **阶段一（只读看板最小闭环）**：平台库基础 Schema → `Data Gateway`（Python FastAPI，支持 **DM8 / Inceptor** 及 SQLite 单测、只读查询、分页、导出、AST 内层 RLS 守卫、超时/行数/并发限流）→ **`Subject → Dataset / Board` 两层解耦模型** → 薄封装 Streamable HTTP `/mcp` 端点 + `skills/` → `slate-sdk.js` + 本地锁定组件版本模板 + 静态规则门禁 → 用 1 个真实分析主题（市场与竞争分析）验证端到端闭环（阶段一不做 `admin-web`）。
2. **阶段二（单主题 AI 问数验证）**：`pi-agent-core` + 受控 Tools + `ask-web` SSE 页面 → 基于 1 个真实主题与 10~20 个高频问题评测准确率、越权与耗时。
3. **阶段三（非研发管理 UI）**：上线 `admin-web`（主题管理、语义草稿生成与版本回滚、`Dataset` 转 `VQR`）。
4. **阶段四（V2 按需扩展）**：内置对话式 AI 建模与看板生成（复用 `/mcp` 工具集与 `pi-agent-core`，面向无外部 Agent 的非研发人员）、企业 SSO/权限中心对接、大导出异步队列、更多数据源方言、断网计算沙箱，以及按需补充填报与审批能力。

---

## 7. 待补充 / 待拍板事项

- [x] 确认 V1 前期最终选定的 1~2 种数据源类型与版本（**达梦 DM8** + **星环 Inceptor**）。
- [x] 确认后端网关技术栈（**Python 3.12 + FastAPI**）。
- [ ] 确认阶段二 AI 问数所选模型 API 名称及评测集。
