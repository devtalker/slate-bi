# 统一数据应用平台架构设计（轻量 BI 看板 + AI 问数）

> **文档状态**：已定稿（统一归口至 `SlateBI`；MVP 聚焦轻量 BI 看板与 `/mcp` 闭环，AI 问数与数据填报/审批均作为 V2+ 可选演进，不纳入 MVP）  
> **前序背景**：[architecture-design.md](../architecture-design.md)（轻量级 BI 报表与填报初版）  
> **相关文档**：[CONTEXT.md](../CONTEXT.md) | [ADR-0001](./adr/0001-hybrid-pi-agent-over-bi-workflow.md) | [ADR-0002](./adr/0002-semantic-as-code-yaml.md) | [ADR-0003](./adr/0003-ast-subquery-wrap-guardrail.md) | [ADR-0004](./adr/0004-v1-no-sandbox-multi-datasource.md) | [ADR-0005](./adr/0005-merge-bi-and-ai-ask-data-gateway.md)

---

## 一、 合并背景与核心价值

将原 `bi-platform`（轻量 BI 看板 + 配置化填报审批）与 **Pi Agent AI 问数方案**合并为单一项目，彻底解决传统商业 BI（如 Smartbi）的三大痛点：
1. **看板开发重画布低效**：改为“配置化网关 + AI 生成标准前端代码（同源 `iframe + bi-sdk.js`）”。
2. **AI 问数工作流呆板**：改为 **Pi（`pi-ai` + `pi-agent-core`）ReAct 动态循环 + Skills + 自我修正**。
3. **两套模型割裂、无法复用**：以**“分析主题（Subject）”**为顶层单元，**一次建模同时驱动固定看板、AI 问数与数据填报**。

---

## 二、 合并后的总体架构蓝图

```text
┌───────────────────────────────────────────────────────────────────┐
│                         上层应用与交互面                           │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │  AI 问数 (Pi)    │  │  轻量 BI 看板    │  │  数据填报/审批   │ │
│  │ 独立 SSE 对话页  │  │同源 iframe + SDK │  │ 可编辑表格 + 审批│ │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘ │
├───────────┴─────────────────────┴─────────────────────┴───────────┤
│               统一管理台（面向非研发：按「分析主题」维护）          │
│   • 数据源 / 权限映射 (AuthProvider)   • Dataset (看板 SQL/筛选器) │
│   • Semantic Model (指标/单位/禁累加)  • VQR / Skills / Form 配置  │
│            （底层：MySQL/PG 版本化 JSON/YAML Schema）              │
├───────────────────────────────────────────────────────────────────┤
│                    统一数据与安全网关 (Data Gateway)               │
│   • DialectAdapter 多方言连接池（DM8 / Inceptor / StarRocks...）  │
│   • 统一 AST 守卫（只读 / 表白名单 / 禁聚合 / 内层行级权限包裹）    │
│   • 分页 / Redis 短缓存 / 流式 Excel 导出 / 全链路审计日志         │
│   • Writeback Engine（免审直写 / 需审暂存 + 审批回调 MERGE INTO）  │
└───────────────────────────────────────────────────────────────────┘
```

### 资产复用矩阵（1+1 > 2）

| 资产 | 服务 BI 看板/填报 | 服务 AI 问数 |
|---|---|---|
| **`Dataset`（预编译查询）** | 指标卡、图表、明细表数据源 | **一键沉淀为 `VQR`（已验证查询库）**，高频确定性问法零幻觉复用 |
| **`options_dataset`（筛选器选项）** | 级联下拉框与远程搜索回显 | **直接复用为 `lookup_dim()` 维度枚举对齐工具** |
| **`Semantic Model`（语义定义）** | 统一字段口径与单位展示 | 约束 AI 推理（可加性、加权公式、禁 `SUM`、`COMP_ID` 规则） |
| **`AuthProvider` + `Data Gateway`** | 看板行权、分页、缓存、Excel 导出 | Agent 只读 SQL 执行、行权内层包裹、`export_sql_to_excel` |

---

## 三、 3 项关键设计统一结论

| 差异点 | 合并前分歧 | 统一标准 |
|---|---|---|
| **行级权限注入** | `bi-platform` 外层 `WHERE` vs AI 问数 AST 内层包裹 | **统一采用 AST 内层子查询包裹（Fail-Closed）**，对固定 `Dataset` 与 AI 生成 SQL 一套逻辑通吃 |
| **数据源范围** | `bi-platform` 单写 Inceptor vs AI 问数多数据源 | **统一抽象 `DialectAdapter`**，分析查询按主题选 DM8 / Inceptor / StarRocks 等；填报暂存用 MySQL/PG，正式落盘用目标事务表 |
| **配置存储与维护** | 文件级 YAML vs DB 版本化 + Web UI | **底层统一 DB 版本化存储 JSON/YAML Schema**（支持导入导出与回滚），表层提供面向非研发的轻量 Web 管理 UI |

---

## 四、 核心数据库 Schema 草案（平台关系型库 MySQL/PG）

用于支撑“全局共享 + 按分析主题创建”及版本化发布：

| 表名 | 作用 | 核心字段 |
|---|---|---|
| `sys_datasource` | 全局数据源连接配置 | `id`, `code`, `dialect` (`dm8`/`inceptor`/`pg`/`starrocks`), `conn_config_enc`, `readonly_flag`, `timeout_sec` |
| `sys_user_row_perm` | MVP 行级权限映射表（`AuthProvider` 实现） | `id`, `user_id`, `subject_code`, `perm_field`, `allowed_values_json`, `updated_at` |
| `bi_subject` | 分析主题（顶层组织单元） | `id`, `code`, `name`, `default_datasource_id`, `status`, `owner_id` |
| `bi_semantic_version` | 主题语义模型（草稿/发布版本快照） | `id`, `subject_id`, `version_no`, `schema_json` (表粒度/指标/单位/禁累加/同义词), `status` (`draft`/`published`), `published_at` |
| `bi_dataset` | 查询数据集（看板 + 筛选器 + 可标为 VQR） | `id`, `subject_id`, `code`, `mode` (`full`/`paged`), `sql_template`, `params_schema_json`, `row_perm_field`, `is_vqr`, `cache_ttl` |
| `bi_skill` | 主题分析技能（按需加载） | `id`, `subject_id`, `code`, `title`, `trigger_desc`, `content_md`, `status` |
| `bi_form` | 填报模型配置 | `id`, `subject_id`, `code`, `target_table`, `primary_keys_json`, `columns_schema_json`, `approval_required`, `workflow_code` |
| `bi_form_batch` | 需审填报暂存与审批状态表 | `batch_id`, `form_id`, `submit_user`, `rows_json`, `status` (`draft`/`pending`/`approved`/`rejected`), `approval_instance_id` |
| `sys_audit_log` | 全链路查询/写入/AI 问数审计日志 | `id`, `user_id`, `subject_code`, `source` (`dashboard`/`ai_ask`/`form`), `raw_prompt`, `raw_sql`, `rewritten_sql`, `guard_result`, `row_count`, `elapsed_ms` |

---

## 五、 统一 Data Gateway 与 4 层防越权

1. **身份上下文隔离**：`user_id`、`role`、`allowed_values` 由后端鉴权中间件通过 `AuthProvider` 构造为不可变 `RequestContext`，对前端传参和 AI Agent 均不可见。
2. **AST 解析与内层子查询包裹（Fail-Closed）**：
   - 使用 `sqlglot` 解析，仅允许单条 `SELECT`；递归校验所有物理表白名单（含 CTE、子查询、`UNION`）；禁 `SELECT *`；检查 `forbid_agg`（如拦 `SUM(CAP)`）。
   - 行级权限包裹写法：
     ```sql
     SELECT COMP_NM, M_SQ
     FROM (
         SELECT * FROM YXUSER.ADS_SALE_MKT_COMP_ENT_M
         WHERE COMP_LOCATE_AREA IN ('宁夏银川区域', '宁夏吴忠区域')
     ) AS __secured_t0
     WHERE ...
     ```
   - 解析失败一律拒绝执行。
3. **数据库层硬兜底**：只读账号 + 单查询超时 + 最大返回行数 + 连接池并发限制 + Redis 短缓存。
4. **防间接推算与红队回归**：限制低权限角色查询跨区域汇总；将 Prompt 注入、`OR 1=1`、`UNION` 偷表、注释绕过、`SUM(CAP)` 等红队用例纳入 CI；全链路写 `sys_audit_log`。

### 5.1 内置 `/mcp` 端点与两层解耦资产工作流

为直接复用 Claude Code / Cursor / Codex 等外部 AI Coding 客户端，`Data Gateway` 上层挂接一层薄封装的 **无状态 Streamable HTTP `/mcp` 端点**（与内部服务共用同一套核心逻辑）：

- **鉴权与审计**：采用个人 Bearer Token（如 `Authorization: Bearer <token>`）鉴权，继承持有人的账号角色与 RLS，支持即时吊销并写入 `sys_audit_log`。
- **两层解耦模型（`Subject → Dataset / Board`）**：
  - **模型层（`Dataset`）**：独立沉淀在 `Subject` 下，可被多个看板与 AI 问数（`VQR` / 枚举对齐）多对多复用，统一维护 SQL 模板、参数声明与行级权限字段。
  - **表现层（`Board`）**：不含 SQL，仅通过 `board.yaml` 声明引用的 `dataset_id`，前端 `index.html` 仅通过 `slate-sdk.js`（`slate.query()` / `slate.export()`）取数，并可搭配 `mock/` 模拟数据进行本地快速预览。
- **核心工具分组**：
  1. **主题与模型**：`list_subjects`、`list_datasets`、`upsert_dataset`
  2. **库表探索与试跑**：`inspect_schema`、`execute_readonly_sql`（单语句、禁 DML/DDL、强制 `LIMIT`）
  3. **看板页面管理**：`put_board_page`、`read_board_page`、`release_board`（触发静态规则检查与版本快照）
- **AI 开发护栏**：通过仓库内 `skills/` 目录提供标准前端模板与约束说明，指导 AI 客户端正确调用 `slate-sdk.js` 与契约。
- **后续演进（低优先级 / 非 MVP）**：平台内置**对话式 AI 建模与看板生成入口**，直接复用上述同一套受控工具与 `pi-agent-core` 底座，消除非研发人员缺乏外部 AI Coding 客户端的门槛与跨平台割裂感。

### 5.2 极简权限配置边界（V1 不自建重型组织/RBAC）

为保持开源版轻量开箱即用、内网落地时不与现有 IAM 冲突，V1 **不自建**多级部门树、岗位、用户组继承及按钮级 RBAC，仅提供“可插拔 `AuthProvider` + 极简内置兜底”：

- **看板权限（可见范围 `visibility`）**：支持三种扁平模式——`owner`（仅创建者与 `admin`，草稿默认）、`authenticated`（所有已登录用户）、`allowlist`（指定 `user_id` 或外部角色编码列表）。内网接入时复用现有门户菜单权限，并由 `AuthProvider.can_access(user, report)` 做网关校验。
- **数据权限（行级映射 `sys_user_row_perm`）**：
  - 开发态在 `Dataset`/`Subject` 中声明受控字段（如 `row_perm_field: COMP_LOCATE_AREA`），未命中规则一律默认拒绝（Fail-Closed）。
  - 授权态在独立部署下维护扁平表（支持简单 CRUD 或 CSV/Excel 批量导入；仅显式配置 `["*"]` 才放行全量）；企业接入时通过替换 `AuthProvider` 对接现有权限中心接口或权限视图，返回统一的 `{ perm_field: allowed_values }` 供 AST 守卫注入内层子查询。
- **内置角色收敛**：仅保留 `admin` / `developer` / `viewer` 三个固定角色与个人 MCP Token 签发/吊销能力。

---

## 六、 AI 问数（Pi Agent）运行链路

- **底座**：复用开源 **Pi（`pi-ai` + `pi-agent-core`）**，禁用原生 `bash`/`write`/`edit`。
- **受控 Tools**：
  1. `search_meta()`：查当前主题已发布 `bi_semantic_version`；
  2. `load_skill()`：按需加载 `bi_skill`；
  3. `lookup_dim()`：复用 `bi_dataset` 的选项数据集做实体对齐；
  4. `run_vqr()`：优先命中 `is_vqr = true` 的已验证数据集模板；
  5. `run_sql()`：受控 AI 生成只读 SQL → 经 AST Guardrail 校验与包裹执行，报错或命中禁令自动修正（最多 2~3 次）；
  6. `export_sql_to_excel()`：经权限校验后流式查库直出 `.xlsx`（不经过 LLM）。
- **模型切换能力**：MVP 直连公有云强模型 API；在 Tool 返回层预留 `result_sanitizer` 开关，后续可无痛切换至混合模式或内网私有化模型。

---

## 七、 计算沙箱与文件生成边界

- **V1 暂不引入 `run_python` 与 K8s 计算沙箱**：砍掉 LLM 自由写代码生成 Excel/PPT，仅保留确定性的模板导出和 `export_sql_to_excel` 直出（写入文本以 `=`/`+`/`-`/`@` 开头时强制转 string 防公式注入）。
- **V2 演进预留**：确有定制统计/自由排版 PPT 需求时，在 K8s 中独立部署 1 个无网、零 DB 凭证、预装 `pandas`/`openpyxl`/`python-pptx`/`matplotlib`/`fonts-noto-cjk` 的 `sandbox-service`（1~2 Pod，每次请求独立 UUID 目录 + 独立子进程 + 并发信号量限流 + 超时强杀）。

---

## 八、 V1 已确认决策与推荐目录结构

### 8.1 V1 决策汇总

| 决策项 | V1 最终结论 |
|---|---|
| **Agent 底座** | Pi（`pi-ai` + `pi-agent-core`）混合式架构 |
| **语义与配置维护** | DB 版本化 JSON/YAML Schema + 面向非研发的轻量 Web 管理 UI（全局共享 + 按分析主题创建） |
| **大模型与出域** | MVP 使用公有云强模型 API（预留 `result_sanitizer` 钩子与多模型配置） |
| **数据源** | 保留 `DialectAdapter` 接口抽象，但 **V1 前期仅聚焦 1~2 种目标数据源**（按主题配置），不盲目扩展多方言 |
| **权限粒度与来源** | 行级权限（AST 内层子查询包裹）；MVP 独立权限表 `sys_user_row_perm` + 抽象 `AuthProvider`；需先实测目标方言的 `sqlglot` 解析成功率 |
| **大模型与出域** | V1 暂不考虑多模型无缝切换；仅需确认当前选定模型 API 是否通过安全/数据出域审查（DDL、字段注释、枚举值） |
| **填报写入边界** | 目标表由用户/数据团队决策配置；网关强制兜底**单批最大行数上限**、**审批回调幂等键**与**失败重试/告警**（高频并发填报建议落 OLTP 库） |
| **计算沙箱与文件** | V1 不上沙箱；仅保留模板导出与 `export_sql_to_excel`（后续需补行数上限、并发限流与异步队列） |
| **前端工作面与模板** | 固定看板/填报：内网实名内部开发定位，`iframe + bi-sdk.js`（可采用 `pages` 子域部署）；**统一本地模板、锁死组件版本、禁用外部 CDN/资源**；上线前配简单静态规则门禁（禁裸 `fetch`/`axios`/`window.parent`/无防抖轮询） |
| **当前优先级** | **先跑通只读查询底座与 1~2 个真实看板验证**，再接单主题 AI 问数评测，最后补填报与 `admin-web` |

### 8.2 推荐项目目录骨架（`bi-platform/`）

```text
bi-platform/
├── CONTEXT.md                     # 统一术语表
├── docs/
│   ├── unified-architecture.md    # 本文档
│   └── adr/                       # 0001~0005 架构决策记录
├── gateway/                       # 统一 Data Gateway（多方言 + AST Guardrail + 缓存 + 导出 + 填报）
│   ├── dialects/                  # dm8.py / inceptor.py / pg.py ...
│   ├── auth_provider.py           # MVP 独立权限表实现（可替换为企业权限中心）
│   ├── ast_guard.py               # sqlglot AST 校验与内层子查询包裹
│   ├── dataset_engine.py          # 预编译查询 / 分页 / 排序 / Redis 缓存
│   ├── writeback_engine.py        # 填报校验 / 暂存 / 审批回调 / MERGE INTO
│   ├── mcp_server.py              # 可选薄封装：Streamable HTTP /mcp 端点（复用网关与鉴权）
│   └── excel_exporter.py          # 流式 Excel 导出（防公式注入）
├── skills/                        # 面向外部 AI Coding 客户端的看板开发规范、模板与护栏
├── ai-engine/                     # 基于 pi-agent-core 的 AI 问数服务
│   ├── agent.ts                   # ReAct 循环 + 树状 Session + SSE 流式输出
│   ├── context_loader.ts          # 精简主题表清单 / Skill 目录 / 时间锚点注入
│   └── tools/                     # search_meta / load_skill / lookup_dim / run_vqr / run_sql / export_excel
├── admin-web/                     # 非研发轻量管理 UI（主题 / 语义草稿AI生成 / Dataset / VQR / Skill / Form）
├── ask-web/                       # 独立轻量 AI 问数 SSE 前端（表格 / ECharts / 溯源 / 点踩）
└── dashboards/                    # 固定看板静态目录（同源 iframe + bi-sdk.js）
```

---

## 九、 PoC 前置验证清单（动工前必查）

在全面编码前，先完成以下 3 项硬验证，避免方向性返工：

| 序号 | 验证项 | 验证内容 | 风险与处理 |
|---|---|---|---|
| **1** | **SQL 方言与 AST 守卫兼容性** | 用真实业务中最复杂的 20~30 条 SQL（含目标库如 Inceptor / DM8 的常用函数、`ROW_NUMBER`、`WITH` CTE、动态注释块），实测 `sqlglot` 解析成功率及内层子查询包裹后的执行计划与耗时。 | `sqlglot` 原生不支持达梦 DM8 与星环 Inceptor；若 `Fail-Closed` 大面积误杀合法查询，需明确自定义方言适配范围，或在固定看板场景优先依赖预编译参数 + 只读视图。 |
| **2** | **AI 问数数据出域合规** | 向信息安全/客户确认：当前选定模型 API 是否允许接收表结构（DDL）、字段注释、业务指标与维度枚举值。 | 若不允许出域，须在接入前直接基于内网可落地模型实测准确率，避免中途推翻重做。 |
| **3** | **填报写入工程兜底** | 明确单批最大行数限制、审批回调幂等键（防重复投递脏写）、失败重试与告警机制；若目标表为 Inceptor/Holodesk 正式表，评估并发写锁与小文件 Compact 策略。 | 避免 `UNION ALL` 拼接巨型 SQL 触发解析/内存限制，以及回调重试导致的重复写入。 |

---

## 十、 分阶段实施路线（收敛版）

避免同时铺开 `gateway` + `ai-engine` + `admin-web` + `ask-web` 四条线，按风险最低顺序推进：

1. **阶段一（MVP：轻量 BI 看板 + `/mcp` 完整闭环）**：实现 `Data Gateway`（支持 DM8 / Inceptor 及 SQLite 演示、只读查询、短缓存、审计落库、AST 内层 RLS 守卫、超时/行数/并发限流）→ `Subject → Dataset / Board` 两层解耦 + 无状态 `/mcp` + `skills/` → `slate-sdk.js` + 本地锁定组件模板 + 静态规则门禁 → 用真实业务场景与开源 Demo 完成端到端验证（MVP 不含 AI 问数、填报审批与 `admin-web`）。
2. **阶段二（V2：非研发管理 UI 与企业能力）**：上线 `admin-web`（数据源/主题/数据集/行级权限配置与版本回滚）、对接企业 SSO/权限中心、大导出异步队列、更多数据源方言。
3. **阶段三（V2+：AI 问数、内置对话开发与扩展）**：按需接入单主题 AI 问数（`pi-agent-core` + `Semantic Model` + `VQR`）、平台内置对话式建模与看板生成（复用 `/mcp` 工具集）、K8s 断网 `sandbox-service` 或 `Writeback Engine`（填报与审批）。
