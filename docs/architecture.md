# ExcelDiff — Architecture

## High-level

Two independent apps communicating over HTTP/REST:

```
┌────────────────────┐        HTTP/JSON        ┌────────────────────────┐
│  Frontend (Vite)   │  ───────────────────▶   │  Backend (FastAPI)     │
│  React + TS + TW   │   /api/* (proxied in    │  routes → services     │
│  localhost:5173    │   dev to :8000)         │  localhost:8000        │
└────────────────────┘        ◀───────────────  └────────────────────────┘
                                                   │
                                     Pandas (read/compare) + OpenPyXL (report)
```

## Backend design principles

1. **Thin routes, fat services.** HTTP handlers in `app/api/routes/` only
   parse/validate requests (via Pydantic) and delegate to `app/services/`.
   The comparison engine (Sprint 4) is pure Python with **no FastAPI imports**,
   so it is unit-testable in isolation.
2. **Config as data.** All limits and toggles live in `app/config.py`
   (`pydantic-settings`), overridable by env vars prefixed `EXCELDIFF_`.
3. **Uniform errors.** Typed exceptions in `app/core/errors.py` map to
   consistent JSON (`{"error": {"code", "message"}}`) with correct HTTP codes.
   Unexpected exceptions never leak internals or spreadsheet contents.
4. **Untrusted input.** Uploaded files are validated by content (not just
   extension), size-limited, stored under UUIDs in a temp dir, and never
   have formulas/macros executed (Sprints 2 & 10).

## Frontend design principles

- `@/` alias → `src/`. Feature components per sprint under `src/components/`.
- `src/services/api.ts` is the single typed gateway to the backend.
- Design tokens (shadcn/ui CSS variables) support light (default) + dark themes.

## Planned API surface (built incrementally)

| Method | Path | Sprint |
|--------|------|--------|
| GET  | `/api/health` | 1 ✅ |
| POST | `/api/upload` | 2 |
| GET  | `/api/workbook/{file_id}/sheets` | 2 |
| GET  | `/api/workbook/{file_id}/preview` | 2 |
| POST | `/api/compare` | 4 |
| GET  | `/api/compare/{id}` | 5 |
| GET  | `/api/compare/{id}/results` | 5 |
| GET  | `/api/compare/{id}/record/{record_id}` | 6 |
| GET  | `/api/compare/{id}/export` | 7 |

## Comparison engine (Sprint 4 — preview of the core rule)

Records are matched by a **configurable key** (single or composite column),
never by row position. Each matched record is classified independently on two
axes — **position** (moved?) and **values** (modified?) — so a record can be
`Moved + Modified`. Hash/dictionary-based matching keeps it near O(n), not
O(n²). Duplicate keys are surfaced explicitly, never silently dropped.
