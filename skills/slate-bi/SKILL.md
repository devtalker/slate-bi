---
name: slate-bi
description: 在 SlateBI 中开发、调试或修改 BI 数据集（Dataset）与可视化看板（Board）。当用户要求新建或调整分析看板、复刻报表设计稿、编写或排查 SlateBI 数据集 SQL、或通过 SlateBI MCP 端点发布页面时使用。
---

在 SlateBI 中通过 `Subject → Dataset / Board` 两层解耦模型开发看板：先沉淀可复用的服务端 SQL 数据集，再编写无 SQL、仅调用 `slate-sdk.js` 的纯前端看板页面。

按需加载参考文档（不要预先全部读取）：
- 编写/调试 SQL 模板、参数绑定、AST 安全守卫、RLS 或 DM8/Inceptor 方言差异时，读取 [`references/sql-and-datasets.md`](references/sql-and-datasets.md)。
- 编写看板 HTML/JS、调用 `slate-sdk.js`、排查静态安全门禁或构建 ECharts/复杂表格时，读取 [`references/board-sdk-and-ui.md`](references/board-sdk-and-ui.md)。

## MCP 工具速查

SlateBI 网关在 `/mcp` 暴露无状态 Streamable HTTP 工具（需 `admin` 或 `developer` 角色 Bearer Token）：

| 工具 | 用途 |
|---|---|
| `list_subjects()` | 列出所有分析主题（`code`、默认主 `datasource`、`allowed_tables` 及可选 `extra_datasources` 按源白名单） |
| `list_datasets(subject_code)` | 列出指定主题下已有数据集，优先复用而非重复造轮子 |
| `inspect_schema(datasource, table?, schema?, keyword?)` | 探查库表列表或单表字段结构 |
| `execute_readonly_sql(subject_code, sql, datasource?, row_perm_field?, limit=50)` | 在主题白名单与 RLS 约束下试跑只读 SQL（`limit` 上限 500） |
| `upsert_dataset(subject_code, dataset_id, name, sql, params?, datasource?, row_perm_field?)` | 创建或更新可复用数据集（写入 `datasets/<dataset_id>.yaml`） |
| `read_board_page(subject_code, board_code)` | 读取已有看板元数据与 `index.html` |
| `put_board_page(subject_code, board_code, name, datasets, html, description?, visibility="owner")` | 经静态安全门禁校验后发布看板（写入 `board.yaml` + `index.html`） |

所有技术主键（`id`：UUID 或既有标识）需匹配 `^[a-z0-9][a-z0-9_-]{1,63}$`；可选语义编码（`code`）需匹配 `^[a-z][a-z0-9_-]{1,63}$` 且在同作用域内唯一。看板 `board.yaml` 与 `index.html` 中对上游主题、数据集的引用一律使用不可变主键 `id`（而非可修改的语义 `code`）。

## 开发流程

严格按顺序推进，每步达到完成标准后再进入下一步。

### 1. 盘点主题与表结构

1. 调用 `list_subjects()` 确认目标 `subject_code`、默认主 `datasource`、`allowed_tables` 以及可选的 `extra_datasources`（网关采用 Fail-Closed 策略：仅允许访问主题授权数据源，且白名单按数据源独立隔离）。
2. 调用 `list_datasets(subject_code)` 检查可复用的现有数据集。
3. 对需要新建的数据集，调用 `inspect_schema` 核实表名与字段名，不凭记忆猜测列名。

**完成标准**：已确认目标主题、涉及表均在 `allowed_tables` 中，并列出需复用与需新建的 `dataset_id` 清单。

### 2. 试跑 SQL 并沉淀数据集

1. 针对每项指标/图表/表格编写只读 `SELECT` SQL，先用 `execute_readonly_sql` 实测返回列与样例行（必要时阅读 [`references/sql-and-datasets.md`](references/sql-and-datasets.md)）。
2. 将验证通过的查询通过 `upsert_dataset` 落盘，显式声明所有 `params`（以及需要的 `row_perm_field`）。
3. 同一主题下多个看板共享的口径（如筛选器选项、核心 KPI）保持单一数据集定义，实现 N:M 复用。

**完成标准**：清单中每个新建/修改的数据集均已通过 `execute_readonly_sql` 实测并成功 `upsert_dataset`。

### 3. 编写并发布看板页面

1. 如修改现有看板，先用 `read_board_page` 读取当前实现。
2. 编写单文件 `index.html`（详参 [`references/board-sdk-and-ui.md`](references/board-sdk-and-ui.md)）：
   - 优先使用网关自带的同源静态资源：`/static/slate-sdk.js`、`/static/vendor/echarts.min.js`；需要日期选择器或其他前端组件库时可按需引入外部 CDN（如 `@easepick/bundle`）。
   - 初始化时调用 `slate.configure({ subject: "<subject_code>" })` 与 `slate.autoResize()`。
   - 首屏多数据集并发拉取优先使用 `slate.batchQuery(...)`，单次查询用 `slate.query(...)`，导出用 `slate.exportExcel(...)`。
   - 页面内绝不出现任何 SQL 字符串或数据库连接信息。
3. 调用 `put_board_page` 保存，`datasets` 列表与页面实际调用的 `dataset_id` 保持一致。默认 `visibility="owner"`，确认验收后再按需调整可见范围。

**完成标准**：`put_board_page` 返回 `saved: true`，未触发任何静态安全门禁违规。

### 4. 端到端验收

1. 在浏览器或网关地址 `/boards/<subject_code>/<board_code>/index.html`（或门户 `/`）验证页面渲染。
2. 核对关键指标数值与第 2 步 SQL 实测结果一致，测试筛选器切换与空数据/异常提示，确认控制台无报错且无 4xx/5xx 请求。

**完成标准**：看板首屏与筛选交互均正常渲染、数值与 SQL 口径一致、控制台与网络请求零报错。

## 不可妥协的安全边界

- **SQL 隔离**：所有 SQL 仅存在于服务端 `datasets/*.yaml`，前端只传 `subject_code`、`dataset_id` 与结构化 `params`。
- **静态门禁**：`put_board_page` 会自动拦截 `<script>` 内的裸 `fetch(` / `axios` / `XMLHttpRequest`、`window.parent` / `top.location` / `parent.document` 以及 `setInterval(`；数据交互一律通过 `slate-sdk.js` 完成。
- **权限最小化**：需要行级权限隔离的数据集必须配置 `row_perm_field`，由网关 AST 守卫在内层子查询强制注入过滤条件，不得仅靠前端筛选代替权限。
