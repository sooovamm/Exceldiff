# ExcelDiff — Backend (FastAPI)

REST API that reads two Excel workbooks and reports every meaningful difference.

## Requirements
- Python 3.11+ (tested on 3.12)

## Setup (Windows / PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # optional; sensible defaults exist
```

## Run

```powershell
uvicorn app.main:app --reload
```

- API root:      http://127.0.0.1:8000/
- Health check:  http://127.0.0.1:8000/api/health
- Swagger docs:  http://127.0.0.1:8000/docs

## Test

```powershell
pytest
```

## Layout

| Path | Purpose |
|------|---------|
| `app/main.py` | App factory, CORS, router mount, exception handlers |
| `app/config.py` | Env-driven settings (`pydantic-settings`) |
| `app/api/routes/` | Thin HTTP handlers (validate + delegate) |
| `app/services/` | Business logic — comparison engine lives here |
| `app/schemas/` | Pydantic request/response models |
| `app/core/` | Errors, logging, cross-cutting concerns |
| `tests/` | pytest suite |

Business logic is kept out of route handlers so it stays unit-testable
without HTTP. Endpoints for upload/compare/export are added in later sprints.
