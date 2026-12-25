# SlateBI Agent Guidelines

SlateBI is an AI-native lightweight BI presentation layer built on a decoupled `Subject → Dataset / Board` model, a unified Python FastAPI backend (`server/`), and a stateless Streamable HTTP `/mcp` endpoint.

## Repository Layout

- `server/` — Unified FastAPI backend (`slate_server` package): Data Gateway, `sqlglot` AST guardrail & RLS, `/mcp` endpoint, `static/` (`slate-sdk.js`, local vendored ECharts), and tests. Future admin APIs live here as modules rather than a separate backend service.
- `skills/slate-bi/` — Official Agent Skill for authoring SlateBI datasets and boards via `/mcp`.
- `docs/` — Architecture blueprint ([`docs/unified-architecture.md`](docs/unified-architecture.md)), domain glossary ([`docs/CONTEXT.md`](docs/CONTEXT.md)), and ADRs (`docs/adr/`). `docs/archive/` holds superseded historical drafts—consult only for archaeology.
- `web/` — Standalone Vue 3 + TypeScript + Element Plus portal and lightweight management console (`npm run build` outputs to `web/dist`, served automatically by `server/` at `/`).
- `private/` (git-excluded) — Local-only research, real warehouse configs, and internal boards. Never copy internal schemas, credentials, company names, or competitor artifacts into tracked files.

## Non-Negotiable Architecture & Security Rules

1. **Decoupled two-layer assets**: SQL lives strictly in `datasets/<id>.yaml`; board pages (`boards/<code>/index.html`) must contain zero SQL and fetch data exclusively via `slate.query()` / `slate.batchQuery()` / `slate.exportExcel()`.
2. **Fail-Closed SQL governance**: Every query (including `/mcp` trial runs via `execute_readonly_sql`) must pass template rendering → comment stripping → `sqlglot` AST validation → table allowlist check → inner-subquery RLS wrapping → `LIMIT` capping. Empty `allowed_tables` or missing `allowed_row_values` must deny unless explicitly `["*"]`.
3. **POST-only dataset query APIs**: Keep `/api/datasets/query`, `/batch-query`, and `/export` as `POST` with strict JSON bodies (`extra="forbid"`, see [`docs/adr/0006-post-for-dataset-query-apis.md`](docs/adr/0006-post-for-dataset-query-apis.md)).
4. **Board static gate**: `lint_board_html` forbids raw `fetch`/`axios`/`XMLHttpRequest`, `window.parent`/`top.location`/`parent.document`, and `setInterval`. Third-party static CDN assets are currently permitted.
5. **Original naming**: Keep all asset filenames, SDK globals, and MCP tool names original to SlateBI (`subject.yaml`, `datasets/*.yaml`, `board.yaml`, `slate-sdk.js`, `window.slate`).
6. **Scope discipline**: Keep MVP focused on lightweight BI dashboards + `/mcp`. Do not introduce heavy RBAC/org trees, ETL pipelines, writeback workflows, or AI ask-data unless explicitly requested.

## Development Commands

```bash
# Run unit & API tests
cd server && .venv/bin/pytest -v

# Start local dev server
cd server && .venv/bin/uvicorn slate_server.main:app --host 127.0.0.1 --port 8000

# Build frontend portal & admin console (served automatically by server/)
cd web && npm run build
```

- When running one-off Python scripts that load JPype/DM8 JDBC, terminate with `os._exit(0)` so JVM non-daemon threads do not hang the process.

## Git & Documentation Conventions

- Write all Git commit messages in concise English.
- Commit and push autonomously once a feature, refactor, or fix has passed tests and verification—do not ask for confirmation first.
- Never stage or commit `private/`, `server/.env`, `*.egg-info/`, or real credentials.
- When authoring datasets or dashboards via `/mcp`, follow [`skills/slate-bi/SKILL.md`](skills/slate-bi/SKILL.md).
