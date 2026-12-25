# SlateBI Agent Skills

本目录提供面向 AI Coding 客户端（Claude Code / Cursor / Codex 等）的官方 Skill，配合 SlateBI 网关的 `/mcp` 端点完成“探查 Schema → 沉淀可复用 Dataset → 发布无 SQL 看板”的端到端开发。

## 目录结构

- [slate-bi/SKILL.md](./slate-bi/SKILL.md)：SlateBI 看板与数据集开发主技能
- [slate-bi/references/sql-and-datasets.md](./slate-bi/references/sql-and-datasets.md)：SQL 模板语法、AST 安全守卫、RLS 与数据库方言参考
- [slate-bi/references/board-sdk-and-ui.md](./slate-bi/references/board-sdk-and-ui.md)：`slate-sdk.js` API、静态安全门禁与前端实现参考

## 接入方式

1. **配置 MCP 端点**：将客户端的 Streamable HTTP MCP 服务指向 SlateBI 网关 `/mcp`，并携带开发者 Bearer Token：

```json
{
  "mcpServers": {
    "slate-bi": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer <SLATE_DEV_TOKEN>"
      }
    }
  }
}
```

2. **安装 Skill**：将 `skills/slate-bi/` 复制或软链到对应客户端的 skills 目录（如 `.claude/skills/slate-bi`、`.agents/skills/slate-bi`）。
