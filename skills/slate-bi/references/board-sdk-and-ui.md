# SlateBI 前端 SDK、静态门禁与看板编写参考

编写或修改 `boards/<board_code>/index.html` 及调用 `put_board_page` 时查阅本手册。

## 标准页面骨架

所有看板均为自包含单文件 HTML，挂载于门户 `iframe`（`sandbox="allow-scripts allow-same-origin allow-downloads"`）中运行。

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>看板标题</title>
  <script src="/static/slate-sdk.js"></script>
  <script src="/static/vendor/echarts.min.js"></script>
  <style>
    /* 样式全部内联，不引入外部 CSS / 字体 CDN */
  </style>
</head>
<body>
  <div id="app"></div>
  <script>
    slate.configure({ subject: "your_subject_code" });
    slate.autoResize();

    async function loadDashboard(params) {
      const data = await slate.batchQuery([
        { key: "kpi", dataset_id: "sales_kpi", params },
        { key: "trend", dataset_id: "sales_trend", params }
      ]);
      // 使用 data.kpi.rows / data.trend.rows 渲染页面
    }

    loadDashboard({ p_biz_mon: "2026-03" });
  </script>
</body>
</html>
```

## `slate-sdk.js` API 参考

### `slate.configure(opts)`
- `subject`（必填）：默认 `subject_code`，供后续 `query` / `batchQuery` / `exportExcel` 省略第三个参数时使用。
- `token`（可选）：开发模式同源访问时网关会自动兜底 dev token；如需显式指定 Bearer Token 可传入。
- `apiBase`（可选）：默认同源 `""`。

### `await slate.query(datasetId, params?, subjectCode?)`
调用 `POST /api/datasets/query`，返回：

```json
{
  "columns": ["ORG_NAME", "TOTAL_AMT"],
  "rows": [{ "ORG_NAME": "华东区", "TOTAL_AMT": 1280.5 }],
  "row_count": 1,
  "elapsed_ms": 42,
  "rls_applied": false
}
```

### `await slate.batchQuery(queries, subjectCode?)`
调用 `POST /api/datasets/batch-query`（单次最多 20 条，服务端 `asyncio.gather` 并发执行）：
- `queries`：数组，每项为 `{ key?, dataset_id, params? }`（省略 `key` 时默认以 `dataset_id` 作为结果键）。
- 返回：`{ [key]: { columns, rows, row_count, elapsed_ms } }`。
- **推荐做法**：看板首屏及全局筛选器变更时，将独立的卡片、图表、明细查询合并为一次 `batchQuery`，减少往返并提升加载速度。

### `await slate.exportExcel(datasetId, params?, filename?, subjectCode?)`
调用 `POST /api/datasets/export` 并触发浏览器下载 `.xlsx`（服务端自动按 `export_columns` 映射表头并防公式注入）。

### `slate.autoResize()`
通过 `ResizeObserver` 向宿主门户发送 `postMessage` 自动调整 `iframe` 高度。看板初始化时调用一次即可，不要手动访问 `window.parent`。

## 静态安全门禁规则（`lint_board_html`）

`put_board_page` 在保存前会强制检查以下 3 项规则，任一命中即保存失败：

1. **禁止裸网络请求**：`<script>` 内不得出现 `fetch(`、`axios`、`XMLHttpRequest`。所有数据交互统一使用 `slate.query` / `slate.batchQuery` / `slate.exportExcel`。
2. **禁止宿主 DOM 逃逸**：`<script>` 内不得出现 `window.parent`、`top.location`、`parent.document`。
3. **禁止无节流轮询**：`<script>` 内不得出现 `setInterval(`。

**静态资源与 UI 组件库建议**：
- 网关自带同源基础库（离线/内网可用）：`/static/slate-sdk.js`、`/static/vendor/echarts.min.js`。
- 含日期选择器、下拉筛选、分页表格等丰富交互的看板，推荐统一引入 **Vue 3 + Element Plus（中文 locale）** 全家桶 CDN，保持控件风格一致，避免拼凑零散原生表单元素：
  - `https://cdn.jsdelivr.net/npm/element-plus@2.9.5/dist/index.css`
  - `https://cdn.jsdelivr.net/npm/vue@3.5.13/dist/vue.global.prod.js`
  - `https://cdn.jsdelivr.net/npm/element-plus@2.9.5/dist/index.full.min.js`
  - `https://cdn.jsdelivr.net/npm/element-plus@2.9.5/dist/locale/zh-cn.min.js`
  - **关键注意（In-DOM 模板规则）**：单文件 HTML 中禁止对 `<el-*>` 自定义组件使用 `/>` 自闭合语法（HTML5 解析器会误吞后续节点），必须全部写成显式闭合标签 `<el-xxx ...></el-xxx>`。

## 前端实现要点

- **健壮性**：对数值做 `Number(v ?? 0)` 与 `isNaN` 兜底，明确处理 `rows.length === 0` 的空态展示与 `try/catch` 错误条，避免单个图表异常拖垮整页。
- **ECharts 生命周期**：每个图表容器只 `echarts.init` 一次并缓存实例，刷新数据时调用 `chart.setOption(option, true)`；除 `window.resize` 外，务必用 `ResizeObserver` 监听图表容器并在 Grid 卡片上加 `min-width: 0`，避免 `iframe` 切换或滚动条出现导致图表宽度计算偏窄。
- **复杂报表与合并单元格**：多级表头、区域/企业 `rowspan` 合并与小计行在前端基于 `rows` 分组渲染，保持 SQL 干净可复用；大数据量明细表在前端做分页（如每页 20/50 条）并提供 `slate.exportExcel` 导出全量明细。
- **列大小写一致**：DM8 默认返回大写列名，SQLite/Inceptor 常返回小写列名；渲染前以 `execute_readonly_sql` 实测的 `columns` 为准，或统一写辅助函数按大小写无关取值。
