# SlateBI SQL 模板、AST 守卫与方言参考

编写或调试 `datasets/<dataset_id>.yaml` 及调用 `upsert_dataset` / `execute_readonly_sql` 时查阅本手册。

## 模板语法与渲染顺序

网关在送入 `sqlglot` AST 解析前，严格按以下四步处理 SQL 模板：

1. **条件注释块**：`/*% if p_xxx %*/ ... /*% end %*/`
   - 当参数 `p_xxx` 存在且非空（非 `None`、非空白字符串、非空列表）时保留块内 SQL，否则替换为空格。
2. **安全剥离普通注释**：移除单引号字符串之外的 `--` 与 `/* */` 注释。
   - 注释中的示例 `${p_xxx}` 不会被误识别为绑定参数；单引号字符串内的 `'--'`、`'/*'` 会原样保留。
3. **可选条件块**：`{[ col = '${p_xxx}' ]}`
   - 块内所有 `${...}` 参数均非空时保留内部表达式，否则替换为 `1=1`。
4. **参数占位符提取**：`'${p_xxx}'` 或 `${p_xxx}`
   - 替换成 AST 安全的哨兵 token，最终编译为对应数据库驱动的参数化绑定（杜绝 SQL 拼接注入）。
   - **列表参数**：传入数组 `["A", "B"]` 时自动展开为逗号分隔绑定，可直接写成 `WHERE org_code IN (${p_orgs})`。列表不可为空。
   - **严格声明**：若数据集声明了 `params`，SQL 中出现任何未在 `params` 列表声明的 `${...}` 都会报错；必填参数缺失时报错。

示例：

```sql
SELECT org_name, SUM(sales_amt) AS total_amt
FROM ads_sales_monthly
WHERE biz_mon = '${p_biz_mon}'
  AND {[ region_code = '${p_region}' ]}
  /*% if p_org_list %*/
  AND org_code IN (${p_org_list})
  /*% end %*/
GROUP BY org_name
ORDER BY total_amt DESC
```

## AST 安全守卫与行级权限（RLS）

所有数据集查询和 `execute_readonly_sql` 都会经过 `sqlglot` AST 编译与校验（Fail-Closed）：

- **仅允许单条只读查询**：拦截任何 DDL/DML（`INSERT`/`UPDATE`/`DELETE`/`DROP`/`MERGE` 等）及多语句。
- **表白名单强校验**：查询引用的每张物理表必须命中所在 `subject.yaml` 的 `allowed_tables`；若 `allowed_tables` 为空则全部拒绝。
- **内层子查询 RLS**：当数据集配置了 `row_perm_field` 时，网关自动把受控物理表重写为内层子查询 `(SELECT * FROM tbl WHERE <row_perm_field> IN (...))`，在聚合（`GROUP BY`）与 `JOIN` 之前完成行过滤。
  - 若当前用户在对应字段上无授权值（空列表），Fail-Closed 直接拒绝；仅显式 `["*"]` 跳过过滤。
  - 多表关联时，如仅部分表含权限字段，可在 `datasets/<id>.yaml` 中通过 `rls_target_tables` 显式指定需包裹的表名。
- **自动行数封顶**：查询会被强制加上限（默认 `5000` 行，`execute_readonly_sql` 上限 `500` 行，Excel 导出上限 `50000` 行）。

## 数据集 YAML 完整字段

`upsert_dataset` 会写入 `<workspace>/<subject_code>/datasets/<dataset_id>.yaml`，完整可选字段如下：

```yaml
id: monthly_sales_kpi
name: 月度销售核心指标
datasource: dm8              # 可选，省略时继承 subject.yaml 的 datasource
sql: |
  SELECT ...
params:
  - p_biz_mon
  - p_region
row_perm_field: org_code     # 可选，启用服务端 AST RLS
rls_target_tables:           # 可选，多表 JOIN 时限定 RLS 注入目标表
  - ads_sales_monthly
forbid_select_star: false    # 可选，是否禁止 SELECT *
forbid_aggs: []              # 可选，禁止对指定列做特定聚合，如 [["SUM", "unit_price"]]
max_rows: 2000               # 可选，覆盖默认最大返回行数
export_columns:              # 可选，Excel 导出的列名与顺序映射
  org_name: 组织名称
  total_amt: 销售额(万元)
```

## 方言注意事项

- **达梦 DM8（`dm8`）**：
  - 基于自定义 `Dm8Dialect(Oracle)` 解析与生成，支持 `DAYOFWEEK(...)`、`NVL`、`TO_CHAR`、`ADD_MONTHS`、窗口函数与 CTE。
  - 日期格式化与月份计算尽量使用标准 `TO_CHAR` / `TO_DATE` / `SUBSTR`，避免依赖未收录的专有语法糖。
  - 字段别名在 DM8 默认返回大写（除非双引号包裹），前端读取 `row` 键名时请以 `execute_readonly_sql` 实际返回的 `columns` 大小写为准。
- **星环 Inceptor（`inceptor`）**：
  - 使用 Hive/Spark 风格方言解析；单查询受并发上限约束，看板首屏避免一次性并发过多重型全表扫描，优先在数仓层使用 `ads_*` / `dws_*` 汇总表。
- **SQLite（`demo_sqlite`）**：
  - 用于本地单测与开源零配置演示，注意日期函数使用 `strftime` / `substr`，无 `NVL`（改用 `COALESCE`）。
