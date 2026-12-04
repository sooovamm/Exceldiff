# ExcelDiff — Frontend (React + TypeScript + Vite)

Single-page app for uploading, configuring, and reviewing spreadsheet
comparisons. Styled with Tailwind CSS + shadcn/ui conventions.

## Requirements
- Node.js 18+ (tested on Node 20/26)

## Setup

```powershell
cd frontend
npm install
```

## Run (dev)

```powershell
npm run dev
```

Opens http://localhost:5173. The dev server proxies `/api/*` to the FastAPI
backend at http://127.0.0.1:8000, so run the backend too (see `../backend`).

## Build

```powershell
npm run build      # type-check + production bundle into dist/
npm run preview    # serve the production build locally
```

## Stack
- **Vite 6** — dev server + bundler
- **React 18 + TypeScript** (strict)
- **Tailwind CSS 3** with shadcn/ui design tokens (light + dark themes)
- **lucide-react** — icons
- **recharts** — charts (dashboard, Sprint 5)

## Layout

| Path | Purpose |
|------|---------|
| `src/App.tsx` | Root shell (Sprint 1: backend health check) |
| `src/services/api.ts` | Typed API client |
| `src/lib/utils.ts` | `cn()` className helper |
| `src/components/` | UI + feature components (added per sprint) |
| `src/pages/` | Route-level screens |
| `src/types/` | Shared TypeScript types |

`@/` is aliased to `src/` (see `vite.config.ts` / `tsconfig.app.json`).
