---
status: accepted
---

# 数据集查询、批量查询与导出接口统一使用 POST + JSON Body

`Data Gateway` 的只读查询与导出接口（`/api/datasets/query`、`/api/datasets/batch-query`、`/api/datasets/export`）以及前端 `slate-sdk.js` 统一采用 **POST + JSON Body**，而不使用 GET query string；仅静态资源与看板页面入口（如 `/boards/{subject}/{board}/index.html`）使用 GET。

## Consequences

- **规避 URL 长度上限**：支持多选筛选器（数十个公司/区域）与 `batch-query` 多查询打包，避免触发浏览器/Nginx `414 URI Too Long`。
- **保留强类型与嵌套结构**：JSON Body 原生区分 `int`、`list`、`null` 与对象数组，避免字符串拆逗号导致的类型歧义或特殊字符截断。
- **降低业务参数泄露风险**：筛选条件（公司、客户、业务维度值等）不出现在 URL、代理/Nginx access log、浏览器历史与 `Referer` 头中。
- **避免中间层误缓存**：防止浏览器或代理对 GET 结果做不当缓存；短缓存统一由服务端按 `(权限范围, dataset_id, params)` 精确控制。
- **调试与分享边界**：底层数据接口不支持直接地址栏粘贴打开；业务分享统一走 `GET` 看板页面 URL。
