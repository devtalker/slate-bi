# AI 驱动的轻量级 BI 报表开发模式探讨

## 1. 背景与现状

### 1.1 传统低代码 BI（以 SmartBI 为例）的现实痛点
在最近宁夏营销项目实施过程中，发现使用 SmartBI 这类低代码平台开发 BI 看板，暴露出越来越明显的效率与工程瓶颈：

1. **传统拖拉拽模式开发效率低**：大量开发时间并未花在业务逻辑上，而是消耗在对齐画布参考线、翻找深层嵌套的属性面板、逐个绑定组件参数与条件格式上。一个较复杂的看板开发，在低代码画布中反复点选调试往往需要数天（初版约 2~3 天，后续微调约 2 天）。
2. **核心计算已下沉，低代码只剩“重外壳”**：数据治理与加工已在数据开发团队完成，BI 侧只是做简单计算。BI 平台实际只承担“参数绑定 + 图表渲染 + 表格填报”的展示壳子，却伴随高昂的商业授权与定制维护成本。
3. **交互与定制上限低，被迫编写大量宏脚本**：低代码组件只能覆盖标准预设场景。一旦出现动态业务需求（例如：按筛选条件动态切换计量单位、根据维度值条件显隐部分图表并自动重排下方布局、复杂的跨筛选器日期校验），开发人员就不得不在平台内编写大量脆弱的宏脚本。这类脚本不仅开发调试极其痛苦、画布微调或平台升级即可能大面积失效，而且样式单一、调整困难、组件受限，整体不够灵活且效率低，违背了低代码原本的初衷。
4. **运行性能与查询调度差**：商业 BI 平台前端通常加载庞大的通用运行时引擎与重型表格渲染器，导致看板首屏白屏时间长、内存占用高；同时存在不合理的 SQL 查询调度（例如多个组件共用同一套查询 SQL 却要重复执行多次），且不支持查询优先级控制（用于性能优化，例如优先加载首屏数据），难以做并发合并与按需缓存。

### 1.2 宏观视角：AI 时代为什么必须变革？低代码还能活几年？
从技术演进的宏观周期来看，传统低代码 BI 平台已经不再是最优解：

- **低代码的历史前提正在消失**：低代码诞生的核心假设是“手写前端与交互代码的成本太高、周期太长”，因此行业不得不通过“牺牲灵活性和性能、引入图形化拖拉拽”来换取开发速度。但在大模型与 AI Coding 工具（如 Codex 等）普及的当下，标准前端代码（HTML/TS/ECharts/可编辑表格）的生成与修改边际成本已经被压低到接近于零，且原生代码几乎没有功能上限。
- **图形化画布成了 AI 时代的“信息壁垒”**：AI 最擅长理解、生成和重构结构化的纯文本代码（SQL、YAML、HTML/JS），却天然不擅长操作闭源商业 BI 的图形化拖拽界面与私有配置树。坚持在传统低代码画布里用鼠标点选配置，本质上是在**用低效的人工操作去适配已经过时的中间抽象层**。
- **低代码还能活几年？**
  - **传统“重画布拖拉拽 + 黑盒宏脚本”的 BI 开发模式，在未来 2~3 年内将加速失去竞争力**。它不会立刻消亡（存量系统的惯性仍在），但会迅速萎缩为仅适用于极简单的临时取数或遗留报表维护。
  - **下一代真正有生命力的形态，是“配置化数据网关 + AI 原生代码生成”**：把底层最需要统一治理的 SQL 执行、参数联动、权限控制、安全校验与填报落盘做成薄而稳的配置化网关；把上层千变万化的 UI 排版、交互逻辑和可视化呈现完全交还给标准代码，由 AI 高效生成。

### 1.3 建设目标
聚焦 BI 看板开发模式本身的升级，构建一套**“前端独立沙箱 + 后端配置化网关 + AI Coding 规范护栏”**的轻量级开发体系：
- **开发模式变革**：用 AI 直接生成可控的前端看板与填报页面，彻底淘汰画布拖拉拽与脆弱的宏脚本。
- **零后端接口开发**：后端通过统一的 YAML/JSON 配置驱动（后期演进为可视化配置），覆盖数据查询、参数联动、分页排序、Excel 导出及数据填报审批。
- **降低门槛与隔离风险**：通过架构沙箱与开发规范护栏，让非研发人员也能在受控边界内使用 AI 工具开发单个看板，互不干扰。

---

## 2. 总体架构设计

```mermaid
flowchart TD
    User["业务/非研发人员 (使用 Codex + 开发规范)"] -->|1. 生成静态页面 & YAML/SQL配置| Repo["看板独立目录 (静态托管)"]
    
    subgraph Portal["现有平台底座 (已具备)"]
        Auth["统一登录 / SSO"]
        RBAC["用户 / 角色 / 数据权限"]
        Approval["现有审批中心"]
    end

    subgraph Frontend["前端沙箱层"]
        Iframe["同源 iframe 挂载 (/pages/看板名/index.html)"]
        SDK["bi-sdk.js (取数 / 导出 / 高度自适应 / 上下文)"]
        Iframe --> SDK
    end

    subgraph Gateway["通用 BI 网关 (研发一次建设，配置驱动)"]
        QueryEngine["Dataset Engine (参数解析 / 权限注入 / 分页 / 缓存)"]
        WriteEngine["Writeback Engine (校验 / 审计注入 / 审批暂存 / MERGE)"]
    end

    subgraph Storage["数据存储层"]
        StagingDB[("平台关系型库 MySQL/PG\n(填报草稿 & 审批暂存表)")]
        Inceptor[("星环 Inceptor\n(分析查询表 & Holodesk 事务填报表)")]
    end

    Portal --> Iframe
    SDK -->|统一 REST API| Gateway
    QueryEngine -->|预编译查询| Inceptor
    WriteEngine -->|免审直写 / 过审回调 MERGE| Inceptor
    WriteEngine -->|需审暂存与状态流转| StagingDB
    WriteEngine <-->|发起审批 & 过审回调| Approval
    Gateway <-->|获取用户与行级权限| RBAC
```

### 核心设计原则
1. **前端物理隔离**：每个看板作为独立静态产物运行在同源 `iframe` 中，单页故障不影响主平台及其他看板。
2. **后端配置驱动**：全平台抽象为 `Dataset`（查询数据集）与 `Form`（填报模型）两个配置概念，新增看板零后端代码开发。
3. **非研发友好**：AI Coding 的上下文与产物严格收敛在单看板目录的 `HTML/JS` 与 `YAML/SQL` 内，不触碰主平台源码。

---

## 3. 前端方案：单看板独立沙箱

### 3.1 物理隔离与挂载机制
- **一看板一目录**：每个看板独立存放（例如 `dashboards/<看板英文标识>/`），构建为独立静态文件或单页 `index.html`（引入固定版本的 ECharts / Vue 或 React / Tailwind / 可编辑表格组件）。
- **同源 `iframe` 挂载**：主平台与静态资源通过 Nginx 反向代理部署在同一域名下（如 `bi.xxx.com/pages/<看板名>/index.html`）。
  - **同源优势**：自动共享主平台登录 Cookie/Session，免去复杂的跨域鉴权转发；前端运行时与样式完全物理隔离，且浏览器 Network 面板可直接排查接口请求。
  - **安全限制**：`iframe` 启用 `sandbox="allow-scripts allow-same-origin allow-downloads"`。

### 3.2 标准化前端 SDK（`bi-sdk.js`）
由研发维护并随看板模板内置，统一封装平台交互，AI 生成页面时只需调用以下接口：
- `bi.query(datasetId, params, options)`：调用通用查询接口，统一处理 Loading、错误提示与登录态失效拦截。
- `bi.batchQuery(queries)`：单看板多组件并发取数封装。
- `bi.exportExcel(datasetId, params, fileName)`：触发服务端通用 Excel 流式导出。
- `bi.getContext()`：通过 `postMessage` 获取主平台下发的用户信息、主题配置及外部钻取参数。
- `bi.autoResize()`：基于 `ResizeObserver` 监听看板高度变化并通知父窗口同步调整 `iframe` 高度，消除双滚动条。
- `bi.saveDraft(formId, rows)` / `bi.submitForm(formId, rows)`：填报草稿保存与提交（含审批状态查询）。

### 3.3 Codex 开发规范护栏
通过项目级开发规范约束 AI 生成行为：
- 严禁修改框架与 SDK 核心代码；
- 严禁手写原生 `fetch`/`axios` 绕过 `bi-sdk`；
- 提供标准 UI 卡片/图表/筛选栏模板与配色规范；
- 内置本地开发代理（将 `/api/bi/*` 转发至测试环境网关），使非研发人员在本地浏览器即可用真实数据实时预览。

---

## 4. 后端方案一：配置化查询网关（Dataset Engine）

将**指标卡、趋势图、分页明细表、下拉筛选选项、参数默认值**全部统一为 `Dataset` 模型，全平台仅暴露 3 个通用接口：
- `POST /api/bi/dataset/query`
- `POST /api/bi/dataset/batch-query`
- `POST /api/bi/dataset/export`

### 4.1 参数联动与动态 SQL
- **选项即数据集**：下拉框选项列表（Option Dataset）与业务图表共用同一套查询引擎。
- **级联依赖声明**：在配置中通过 `depends_on` 声明参数依赖（如 `产品 -> 区域 -> 公司`）。前端筛选框变更时，自动清空下游并重新请求对应的 `options_dataset`。
- **注释风格动态条件块**：SQL 模板采用 `/*% if param %*/ ... /*% end %*/` 语法包裹可选条件，确保 SQL 文件可直接复制到 DBeaver 或命令行工具中执行调试：
  ```sql
  WHERE t.biz_mon = ${p_biz_mon}
    AND t.category = ${p_category}
  /*% if p_region %*/
    AND t.region = ${p_region}
  /*% end %*/
  /*% if p_org_list %*/
    AND t.org_name IN (${p_org_list})
  /*% end %*/
  ```

### 4.2 多形态查询统一（不分页 vs 分页 + 排序）
业务 SQL 本身**不写 `LIMIT` 与外层 `ORDER BY`**，由配置文件中的 `mode` 控制网关行为，统一返回 `{ columns, rows, total, page, pageSize }`：
- **`mode: full`（指标卡、图表、常规下拉框）**：直接执行返回全量数据（网关兜底限制 `max_rows`，如 5,000 行）。
- **`mode: paged`（明细表、大数据量远程搜索参数）**：
  1. 网关自动包裹 `SELECT COUNT(1) FROM (<业务SQL>) _c` 获取总条数（包裹前自动剥离最外层无限制的 `ORDER BY`）；
  2. 校验前端传入的 `sort.field` 是否在 `sortable_fields` 白名单内；
  3. 使用 `ROW_NUMBER() OVER(ORDER BY ...)` 包裹提取当前页（兼容星环 Inceptor 各版本）。
- **大数据量参数分页与回显**：针对上千条数据的筛选器（如项目列表、客户列表），开启 `mode: paged` + `${p_keyword}` 模糊搜索，并支持 `${p_selected_id}` 置顶回显（保证不在第 1 页的默认值/已选值仍可正确展示名称）。

### 4.3 安全与性能底线（网关强制兜底）
1. **防 SQL 注入**：严禁字符串直接替换 `${p_xxx}`。网关必须解析占位符并按配置类型校验后转为 JDBC/Thrift 预编译参数 `?`（数组参数自动按长度展开为 `(?, ?, ?)`）。SQL 仅允许 `SELECT` / `WITH` 开头，禁止分号多语句及任何 DDL/DML 关键词。
2. **行级数据权限自动注入**：网关从登录态获取当前用户授权的组织/区域列表（不信任前端传参）。配置 `row_permission.field` 后，网关自动在外层包裹 `WHERE <field> IN (?, ?)`。
3. **连接池与熔断保护**：统一托管 Inceptor 连接池；强制单查询超时（如 30s）与最大返回行数限制；基于 `(datasetId + 绑定参数 + 权限范围 + 分页参数)` 的哈希做短时缓存（如 Redis 缓存 5 分钟），避免高并发刷垮数仓。

---

## 5. 后端方案二：配置化填报与审批（Writeback Engine）

针对基础主数据维护及日/月业务数据填报，全平台共用通用写入接口：
- `POST /api/bi/form/save-draft`（保存草稿）
- `POST /api/bi/form/submit`（提交生效或发起审批）
- `POST /api/bi/form/delete`（按业务主键删除）
- `POST /api/bi/form/approve-callback`（接收现有审批中心回调）

### 5.1 两段式存储与审批流集成
根据填报模型配置的 `approval.required` 区分两条链路：

1. **免审填报（`approval.required: false`）**
   - 网关校验字段白名单、数据类型、范围约束及写入级行权限（只能操作授权组织的数据）；
   - 后端从登录态强制注入审计字段（创建人、创建时间、修改人、修改时间）；
   - 依据 `primary_keys` 生成 Inceptor/Holodesk 事务表兼容的 `MERGE INTO` 语句（使用 `SELECT ... UNION ALL SELECT ...` 构造 `USING` 源表，规避 Inceptor 不支持多行 `INSERT VALUES` 的限制，空值显式 `CAST(NULL AS ...)`）；
   - 写入成功后自动清理关联查询数据集缓存。

2. **需审填报（`approval.required: true`）**
   - **严禁未审批数据直写 Inceptor 正式 `dwd` 表**，避免污染下游数仓模型与看板指标。
   - **暂存与锁定**：提交时，数据以批次（`batch_id`）形式写入**平台关系型库（MySQL/PG）的通用填报暂存表**，并调用现有审批中心接口发起流程；审批中状态（`PENDING`）下前端表格自动锁定为只读。
   - **过审回调落数仓**：现有审批中心审批通过后回调 `approve-callback` 接口，网关读取暂存批次数据与 YAML 中的目标表配置，**自动执行 `MERGE INTO` 正式写入 Inceptor 正式表**并清缓存；若驳回则退回可修改状态，全程对分析表零污染。

---

## 6. 完整查询与填报模型配置示例（`dashboard.yaml`）

```yaml
dashboard_id: sales_analysis_demo
datasource: inceptor_ads
default_timeout_sec: 30

# ==========================================
# 一、筛选器与参数联动
# ==========================================
filters:
  p_biz_mon:
    label: 年月
    type: month
    required: true
    default_dataset: opt_default_mon

  p_category:
    label: 产品大类
    type: string
    required: true
    default_value: "A类"
    options_dataset: opt_category

  p_region:
    label: 区域
    type: string
    required: true
    depends_on: [p_category]
    options_dataset: opt_region

  p_org_name:
    label: 组织/公司
    type: string
    required: false
    depends_on: [p_category, p_region]
    options_dataset: opt_org_name

  p_project_id:
    label: 重点项目
    type: string
    required: false
    remote_search: true
    options_dataset: opt_project_paged

# ==========================================
# 二、查询数据集定义
# ==========================================
datasets:
  opt_default_mon:
    mode: full
    cache_ttl: 3600
    sql: |
      SELECT TO_CHAR(ADD_MONTHS(CURRENT_DATE(), -1), 'yyyyMM') AS biz_mon FROM system.dual

  opt_org_name:
    mode: full
    cache_ttl: 600
    row_permission:
      field: org_name
    params:
      p_category: { type: string, required: true }
      p_region: { type: string, required: true }
    sql_file: ./sql/opt_org_name.sql

  opt_project_paged:
    mode: paged
    default_page_size: 20
    max_page_size: 50
    params:
      p_keyword: { type: string, required: false }
      p_selected_id: { type: string, required: false }
    sql_file: ./sql/opt_project_paged.sql

  kpi_summary:
    mode: full
    cache_ttl: 300
    params:
      p_biz_mon: { type: int, required: true }
      p_category: { type: string, required: true }
      p_region: { type: string, required: true }
      p_org_name: { type: string, required: true }
    sql_file: ./sql/kpi_summary.sql

  detail_list:
    mode: paged
    default_page_size: 20
    max_page_size: 200
    cache_ttl: 120
    row_permission:
      field: 组织名称
    sortable_fields: [业务月份, 当期销量, 市场份额, 平均单价]
    default_sort: { field: 当期销量, order: DESC }
    params:
      p_biz_mon: { type: int, required: true }
      p_category: { type: string, required: true }
      p_region: { type: string, required: false }
      p_org_list: { type: string_array, required: false }
    sql_file: ./sql/detail_list.sql

# ==========================================
# 三、填报模型定义
# ==========================================
forms:
  monthly_manual_save:
    datasource: inceptor_ads
    target_table: dwd.dwd_sales_manual_m
    primary_keys: [biz_mon, category, region, org_name]
    allow_delete: false
    audit:
      create_user: crt_usr
      create_time: crt_tm
      update_user: mdf_usr
      update_time: mdf_tm
    row_permission:
      field: org_name
    approval:
      required: true
      workflow_code: "sales_month_audit"
    columns:
      biz_mon:   { type: int, required: true }
      category:  { type: string, required: true, enum: [A类, B类, C类] }
      region:    { type: string, required: true }
      org_name:  { type: string, required: true }
      qty:       { type: decimal(20,8), min: 0 }
      price:     { type: decimal(20,8), min: 0 }
      remark:    { type: string, max_length: 500 }
```

---

## 7. 演进路线建议

| 阶段 | 核心交付 | 研发工作重心 | 业务/非研发工作方式 |
|---|---|---|---|
| **阶段一：MVP 试点** | 通用查询网关（Inceptor 连接池、预编译、分页、导出、权限注入）+ `bi-sdk.js` + 开发规范 | 搭建薄底座，跑通首个核心分析看板试点 | 在独立目录编写 `dashboard.yaml` + `.sql`，用 Codex 生成前端页面 |
| **阶段二：填报闭环** | 通用写入网关 + 关系型库暂存表 + 现有审批中心回调对接 | 实现 `MERGE INTO` 自动生成与审批过审落数仓闭环 | 迁移日常主数据维护与月/日报填报页面 |
| **阶段三：配置可视化** | 管理后台可视化配置页面（替代手写 YAML） | 将 YAML Schema 转为表单化配置界面 + 在线 SQL 调试器 | 在后台配好 `datasetId` / `formId`，专注用 AI 生成前端交互 |
