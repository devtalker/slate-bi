---
status: accepted
---

# 选用 Pi Agent 混合式架构替代 Smartbi 静态 Workflow

Smartbi AIChat / 白泽等方案将分析路径写死在可视化 Workflow 中，面对开放式追问与异常下钻显得呆板且前期治理极重；而让大模型裸写 Text-to-SQL 直连数据库又容易产生幻觉与口径错误。因此我们决定复用开源极简的 Pi（`pi-ai` + `pi-agent-core`）作为 AI 问数运行时，保留其 ReAct 动态循环、树状会话和多模型抽象能力，但移除原生编码工具（`bash`/`write`/`edit`），替换为受控的业务 Tools（元数据检索、Skill 加载、枚举对齐、VQR 模板、只读 SQL 网关、模板导出）。

## Considered Options

- **继续使用 Smartbi 静态 Workflow**：合规和标准看板稳，但无法应对探索式分析，且与既有 BI 报表模型复用困难。
- **Claude Agent SDK**：能力完整（MCP/Hooks/Subagents），但强绑定 Anthropic 模型与商业条款，不利于企业内网及国产/私有化模型替换。
- **纯自研 Agent 循环**：无额外收益，需重复实现多模型适配、流式事件与上下文管理。
- **Pi (`pi-ai` + `pi-agent-core`)**：轻量透明、开源无商业绑定、原生多模型兼容、支持树状会话与 SDK/RPC 嵌入，作为首选底座。
