# SlateBI Official Website (Pure Static)

Pure static official landing page for **SlateBI** — zero build step, zero backend dependency, deployable anywhere (GitHub Pages, Cloudflare Pages, Vercel, Nginx, or S3/OSS).

## Features

- **Bright-first design with light/dark theme toggle** (defaults to light mode via `<meta name="color-scheme">` and CSS `light-dark()`).
- **Full bilingual support** (`简体中文` / `English`) with instant switching and `localStorage` persistence.
- **Interactive product philosophy showcase**:
  - Live-animated architecture concept stage (`datasets/*.yaml` → SQL Guardrail → `boards/*/index.html`) with pause/resume accessibility control.
  - Decoupled `Subject → Dataset / Board / /mcp` layer explorer.
  - 6-stage Fail-Closed SQL Guardrail interactive inspector.
- **Modern Web Standards**: native CSS Scroll-Driven Animations with graceful fallbacks and full `prefers-reduced-motion` support.

## Local Preview

```bash
cd website
python3 -m http.server 4173
```

Then open `http://127.0.0.1:4173`.
