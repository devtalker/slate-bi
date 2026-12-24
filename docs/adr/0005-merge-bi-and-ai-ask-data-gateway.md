---
status: accepted
---

# 将 AI 问数与轻量级 BI 平台合并为统一架构

将原 `bi-platform`（轻量 BI 看板 + 配置化填报审批）与 Pi Agent AI 问数方案合并为单一项目，以**“分析主题（Subject）”**为顶层组织单元，共用同一套 **Data Gateway**、**权限上下文（`AuthProvider`）**、**DB 版本化 Schema** 与 **非研发 Web 管理台**。

## Consequences

- **资产一次建模多端复用**：看板 `Dataset` 可一键沉淀为 AI 问数 `VQR`；筛选器 `options_dataset` 可直接复用为 AI 问数的维度枚举对齐工具（`lookup_dim`）。
- **前端多工作面并存**：同源 `iframe + bi-sdk.js` 承载固定看板与填报，独立轻量 Web SSE 页面承载 AI 问数对话（可 `iframe` 嵌回主门户）。
- **MVP 权限与重心**：V1 先使用独立权限表/YAML 映射实现 `AuthProvider`（支持行级权限），后续无缝接入企业权限中心；当前优先实现通用平台内核。
