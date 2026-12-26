---
status: accepted
---

# 坚持受治理的参数化 SQL Dataset，不自建重型指标/维度查询引擎

SlateBI 数据层以 **受治理的参数化 SQL 契约（`Dataset`）** 为核心，涵盖参数模板、只读 AST 守卫、表白名单、内层子查询行级权限（RLS）、`forbid_aggs` 与导出列映射；**不自建**传统 BI 的重型指标/维度建模与动态 SQL 编译引擎（如 Looker LookML、Power BI DAX/星型内存模型、FineBI 指标中心）。

## Context

在主流 BI 架构光谱中，数据建模大致分为四类：
1. **重语义层 / 指标驱动型**（Looker、Power BI、FineBI）：先建模表关系、维度与指标公式，再由引擎将业务人员的拖拽动作动态编译为 SQL。
2. **外置无头语义层型**（Lightdash + dbt MetricFlow、Cube.dev）：指标与维度沉淀在数仓/独立语义层，BI 仅负责消费展示。
3. **SQL 优先 + 轻量元数据型**（Superset、Metabase）：以 SQL 数据集为基础，在 UI 层叠加轻量自定义指标与筛选段。
4. **BI-as-Code / SQL 驱动型**（Evidence.dev、Observable Framework）：无传统指标维度引擎，SQL 直接作为数据集驱动页面，口径统一依赖上游数仓（DWS/ADS 宽表）。

独立的指标/维度管理引擎主要服务于四类强需求：**非技术用户自助拖拽探索**、**多看板复用复杂口径防漂移**、**开放式自然语言 AI 问数**以及**大型企业指标治理（血缘/Owner/指标树归因）**。

SlateBI 当前定位为 **AI-Native 轻量 BI 看板 + `/mcp`**：看板由 AI Coding Agent 编写参数化 SQL（`Dataset`）与前端页面（`Board`）并经人工验收固化，并非面向业务人员的拖拽式画布工具。

## Decision

1. **保持 `Dataset` 为参数化 SQL 契约**：不引入独立的维度/度量实体模型、表间 Join 图谱或运行时多维 SQL 生成器。
2. **口径治理优先前移至数仓层**：复杂跨表关联、指标口径与聚合规则优先沉淀在上游数仓的 DWS/ADS 宽表或 dbt 模型中，SlateBI 仅做轻量聚合、过滤、权限隔离与呈现。
3. **分阶段补齐轻量语义上下文（不造查询引擎）**：
   - **近期（单 `Subject` 下 `Dataset` 增多、出现口径漂移风险时）**：在 `Subject` 层补充**声明式业务口径/词典（Glossary / 轻量指标说明）**，不参与运行时动态拼 SQL，仅作为只读上下文通过 `/mcp` 提供给 AI Agent，约束其生成新 `Dataset` SQL 时遵循统一口径。
   - **阶段三（开启 AI 问数时）**：按 [unified-architecture.md](../unified-architecture.md) 引入 `Semantic Model`（表粒度、指标公式、可加性、计量单位、同义词与禁聚合规则）约束 Agent 推理，并将既有看板 `Dataset` 直接沉淀为 `VQR`（已验证查询库）。
   - **远期（若明确拓展无代码拖拽自助分析）**：优先对接成熟的开源无头语义层（如 dbt MetricFlow、Cube），不在 SlateBI 内部从零手写多维查询引擎。

## Consequences

- **守住轻量内核边界**：彻底规避多事实表扇出（Fan-out）、半可加/比率指标重算、同比环比窗口函数与多方言（DM8 / Inceptor / StarRocks / PG）动态 SQL 编译的超高复杂度。
- **与 AI Coding 工作流天然契合**：SQL 是大模型最擅长的声明式表达，配合 `sqlglot` AST 守卫与 `forbid_aggs` 即可兼顾开发效率与运行期安全。
- **明确的产品取舍**：SlateBI 不追求替代 FineBI / Power BI 的拖拽式自助探索体验；当同一主题下看板数量扩大后，需依赖上游数仓宽表或 `Subject` 级声明式口径词典来防止多条 `Dataset` SQL 间的口径漂移。
