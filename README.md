# Exceldiff

## Running locally

### Prerequisites
- **Python 3.12+**
- **Node.js 18+** (LTS recommended)

You need **two terminals** — one for the backend, one for the frontend.

---

### 1. Backend (FastAPI) — http://127.0.0.1:8001

```powershell
cd backend

# Create and populate a virtual environment (first time only)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run the API (reloads on code changes)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

Interactive API docs: http://127.0.0.1:8001/docs

> **Why call `.\.venv\Scripts\python.exe` directly?** It avoids PowerShell's
> execution-policy block on `Activate.ps1`. If you prefer to activate the venv,
> run once: `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`,
> then `.\.venv\Scripts\Activate.ps1` and you can use plain `python ...`.

---

### 2. Frontend (React + Vite) — http://localhost:5173

```powershell
cd frontend

# Install dependencies (first time only)
npm install

# Start the dev server
npm run dev
```

Open **http://localhost:5173** in your browser.

> The dev server proxies `/api` to the backend at `http://127.0.0.1:8001` by
> default. If you run the backend on a different port, point the proxy at it:
> ```powershell
> $env:VITE_PROXY_TARGET="http://127.0.0.1:8000"; npm run dev
> ```

---

### Tests & production build

```powershell
# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest

# Frontend type-check + production build (outputs to frontend/dist)
cd frontend
npm run build

# Preview the production build locally
npm run preview
```
