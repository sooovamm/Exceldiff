# ExcelDiff — Architecture & Design Decisions

> **Who this is for:** you, the project owner — a plain-language walkthrough of
> how the app is built and *why* each choice was made, so you can read, run,
> change, and extend it with confidence.
>
> Last updated: 2026-11-26.

---

## 0. The 30-second summary

ExcelDiff is **two separate apps** that talk over HTTP:

- A **Python/FastAPI backend** that reads Excel files and runs the comparison.
- A **React/TypeScript frontend** that you click around in.

You upload two spreadsheets, tell it which column identifies a record (the
"key"), and it tells you which records **moved**, **changed**, **went missing**,
were **added**, or are **duplicated** — then lets you download a formatted Excel
report.

The single most important idea: **records are matched by their key value, never
by their row position.** Row 1 in File A and Row 5 in File B can be the *same*
record (just moved), and the app treats them that way.

---

## 1. Project structure (what every folder is for)

```
excel compare/
│
├── decision.md              ← this document
├── README.md                Top-level quick start
├── .gitignore               Keeps venv/node_modules/temp files out of git
│
├── docs/
│   └── architecture.md      Short architecture notes (companion to this file)
│
├── samples/                 Demo workbooks you can test with
│   ├── employees_v1.xlsx
│   └── employees_v2.xlsx
│
├── backend/                 ─────────── THE API (Python) ───────────
│   ├── app/
│   │   ├── main.py          App factory: builds the FastAPI app, CORS,
│   │   │                    error handlers, mounts routes
│   │   ├── config.py        All settings/limits (env-driven)
│   │   │
│   │   ├── api/
│   │   │   ├── router.py     Collects every route module into one router
│   │   │   └── routes/
│   │   │       ├── health.py   GET /api/health
│   │   │       ├── upload.py   upload + sheet/preview endpoints
│   │   │       └── compare.py  compare + export endpoints
│   │   │
│   │   ├── services/        ◀── THE BRAINS (business logic, no HTTP here)
│   │   │   ├── comparison_service.py   The comparison engine (the heart)
│   │   │   ├── excel_service.py        Reads/validates workbooks (pandas)
│   │   │   ├── storage.py              Tracks uploaded files by id
│   │   │   └── report_service.py       Builds the .xlsx report (openpyxl)
│   │   │
│   │   ├── schemas/         Pydantic models = the shape of every request/response
│   │   │   ├── common.py
│   │   │   └── comparison.py
│   │   │
│   │   ├── core/            Cross-cutting plumbing
│   │   │   ├── errors.py    Typed errors → consistent JSON error responses
│   │   │   └── logging.py   Logging setup (never logs spreadsheet contents)
│   │   │
│   │   ├── models/ utils/   (reserved for growth; empty for now)
│   │   │
│   │   ├── requirements.txt Python dependencies (pinned versions)
│   │   ├── pytest.ini       Test configuration
│   │   ├── .env.example     Template for environment variables
│   │   ├── scripts/
│   │   │   └── make_samples.py   Regenerates the sample workbooks
│   │   └── tests/           Automated tests (pytest)
│   │       ├── test_health.py        App boots, basic endpoints
│   │       ├── test_comparison.py    The engine, incl. the worked example
│   │       └── test_api_flow.py      Upload → compare → export over HTTP
│   │
│   └── .venv/               Python virtual environment (not in git)
│
└── frontend/                ─────────── THE UI (React) ───────────
    ├── src/
    │   ├── main.tsx         React entry point
    │   ├── App.tsx          The whole screen flow (upload → config → results)
    │   ├── index.css        Tailwind + the light/dark color tokens
    │   │
    │   ├── components/
    │   │   ├── FileCard.tsx      One upload box (drag-drop, sheet picker)
    │   │   ├── ConfigPanel.tsx   Pick the matching key + options
    │   │   ├── SummaryCards.tsx  The colored count tiles (clickable filters)
    │   │   └── ResultsTable.tsx  Searchable/paginated table + expandable diff
    │   │
    │   ├── services/
    │   │   └── api.ts        The only file that talks to the backend
    │   ├── types/
    │   │   └── comparison.ts  TypeScript mirrors of the backend's data shapes
    │   └── lib/
    │       ├── utils.ts       `cn()` className helper
    │       └── status.ts      Status → label/color mapping
    │
    ├── package.json         Node dependencies + scripts (dev/build)
    ├── vite.config.ts       Dev server + the /api → backend proxy + `@/` alias
    ├── tailwind.config.js   Design tokens (colors, radius)
    ├── tsconfig*.json       TypeScript settings (strict mode on)
    └── node_modules/        Installed packages (not in git)
```

---

## 2. The big architectural decision: two separate apps

**Decision:** split the app into an independent backend and frontend that
communicate only through a REST API.

**Why:**
- **Right tool per job.** Excel parsing and data crunching are far easier and
  more reliable in Python (pandas + openpyxl) than in JavaScript. Rich,
  interactive UIs are far easier in React than in server-rendered Python.
- **Independent development & deployment.** You can restart the UI without
  touching the data engine, and later deploy them separately (e.g. frontend on
  Vercel, backend on Render) without rewriting anything.
- **Testability.** The comparison logic has zero knowledge of HTTP or React, so
  it can be tested in isolation with plain Python.

**The trade-off:** you run two processes locally instead of one. Mitigated by
the dev proxy (below) so it still feels like a single site at
`localhost:5173`.

---

## 3. Technology choices (and why)

| Area | Choice | Why this one |
|------|--------|--------------|
| Backend framework | **FastAPI** | Async, fast, and it generates interactive API docs (`/docs`) for free. Pydantic validation is built in. |
| Excel reading | **pandas** | Industry-standard tabular data handling; reads `.xlsx`/`.xls`, gives us DataFrames that make comparison straightforward. |
| Excel writing | **openpyxl** | Full control over the report: cell colors, frozen panes, column widths, filters. pandas can't style like this. |
| `.xls` (old format) | **xlrd** | pandas needs this engine specifically for legacy `.xls`. |
| Settings | **pydantic-settings** | Limits (file size, CORS, temp dir) come from environment variables, not hardcoded — safe to change per machine/deployment. |
| Server | **uvicorn** | The standard ASGI server to actually run FastAPI. |
| Frontend build | **Vite** | Near-instant dev server and fast builds. The modern default for React. |
| UI language | **TypeScript (strict)** | Catches whole classes of bugs before the app runs; the data shapes are typed end to end. |
| Styling | **Tailwind CSS** | Rapid, consistent styling without hand-written CSS files; themeable via CSS variables (light/dark). |
| Component conventions | **shadcn/ui tokens** | A design-token system (the color variables in `index.css`) that gives a professional, consistent look and an easy path to add polished components later. |
| Icons | **lucide-react** | Clean, consistent icon set. |
| Charts | **Recharts** | Installed for future dashboard charts (Sprint 5+ territory). |
| Backend tests | **pytest + httpx** (via FastAPI's TestClient) | Simple, powerful; TestClient lets us hit the real API in tests without a running server. |

**Version pinning decision:** every dependency is pinned to an exact version
(e.g. `fastapi==0.115.6`). This means the project builds the same way next month
as it does today — no surprise breakage from an upstream update.

---

## 4. How a request flows (end to end)

```
Browser (localhost:5173)
   │  you drop a file / click "Compare"
   ▼
src/services/api.ts   ──HTTP──►  Vite dev server
   │                               │  proxies anything starting with /api
   ▼                               ▼
                          FastAPI (localhost:8000)
                                   │
                    app/api/routes/*.py   ◀── thin: validate input, nothing else
                                   │  calls
                                   ▼
                    app/services/*.py     ◀── the real work happens here
                                   │
                    pandas / openpyxl reads the files
                                   │
                                   ▼
                    Pydantic schema shapes the JSON response
                                   │
                          ◀──────── back to the browser, rendered by React
```

**Decision — "thin routes, fat services":** the route handlers in
`api/routes/` do *only* HTTP concerns (parse the request, call a service, return
the result). All real logic lives in `services/`. This keeps the logic reusable
(a CLI or scheduled job could call the same service) and testable without a web
server.

**Decision — uniform errors:** `core/errors.py` defines typed exceptions
(`ValidationError`, `UnsupportedFileError`, `FileTooLargeError`, `NotFoundError`).
Services raise these; a single handler turns each into a consistent JSON shape
`{"error": {"code", "message"}}` with the correct HTTP status. Any *unexpected*
error returns a generic 500 that **never leaks internals or spreadsheet
contents** — important because the data may be sensitive.

---

## 5. The comparison engine (the heart of the app)

File: `backend/app/services/comparison_service.py`. This is the most important
code in the project, so here's exactly how it thinks.

### 5.1 Matching by key, not by position

Each record gets a **key** built from one or more columns you choose (e.g.
`Name`, or `First + Last` as a composite). The engine builds a dictionary:

```
key value  →  list of rows that have it
```

for each file. Looking a record up is then instant (hash lookup). Comparing the
two files is roughly **O(n)** — it scales to large files — instead of the naive
"compare every row to every other row" which would be **O(n²)** and crawl on big
sheets.

### 5.2 Two independent questions per matched record

For a record whose key exists in **both** files, the engine asks two separate
questions:

1. **Did it move?** → its data-row position differs between the files.
2. **Did it change?** → any *compared* column has a different value.

Combining the answers gives the status:

| Moved? | Changed? | Status |
|:---:|:---:|---|
| no | no | **Unchanged** |
| yes | no | **Moved** |
| no | yes | **Modified** |
| yes | yes | **Moved + Modified** |

**Why two axes instead of one label:** your spec explicitly requires
distinguishing "a record moved" from "a record's values changed," and allowing
both at once. A single flat label couldn't express "Moved + Modified."

Records whose key is **only in File 1** are **Missing**; keys **only in File 2**
are **Added**. This is why a moved record is never mistaken for
"deleted here, added there" — the key ties the two occurrences together.

### 5.3 Row numbers

The engine reports the **real Excel row number** (header is row 1, so data
starts at row 2). This matches what you see when you open the file in Excel, so
findings are traceable back to the source.

### 5.4 Value normalization (so trivial differences aren't flagged)

Before comparing two cell values, each is normalized:

- **Blank cells** become `""` and are **never treated as `0`.** (A blank salary
  and a `0` salary are genuinely different and are reported as a change.)
- **Numbers** compare by value: `50000`, `50000.0`, and `"50,000"` are equal.
- **Dates/timestamps** compare by their ISO value, so display-format
  differences don't count as changes.
- **Text** can optionally be trimmed of surrounding whitespace and compared
  case-insensitively (both on by default — configurable in the UI).

**Why:** without this, you'd drown in false "changes" caused purely by Excel
formatting. These rules were chosen to flag *meaningful* differences only.

### 5.5 Duplicates (handled explicitly, never dropped)

If the same key appears multiple times in a file, the engine:
- **Counts and warns** about it (shown as an amber banner in the UI and a
  `DUP` tag on the rows).
- **Pairs occurrences in order** (1st-with-1st, 2nd-with-2nd); any leftover
  occurrence becomes Missing or Added.

**Why:** silently merging or discarding duplicates would hide real data-quality
problems and could produce wrong conclusions. Your spec's rule #7 — "duplicate
identifiers must be handled explicitly" — is honored here.

### 5.6 Column (structural) differences

Separately from row comparison, the engine reports which columns exist **only in
File 1**, **only in File 2**, or **in both** — so you also see structural
changes between the two spreadsheets.

### 5.7 Header rows (workbooks with title banners)

Real-world spreadsheets often don't put column headers on row 1 — there's a
merged title, an "Instructions" block, or a "Mandatory" marker above them. The
app lets you set the **Header row** per file (the Excel row your real column
titles are on). Rows above it are ignored; data begins on the row after it.

- The UI shows the **detected columns** live as you change the header row, so you
  can tell when it's right (columns named `Unnamed: N` are highlighted amber —
  a sign the header row is wrong).
- Reported Excel row numbers stay accurate regardless of the header offset
  (the engine adds the offset back), and fully-blank padding rows are dropped
  without shifting those numbers.

**Why this matters:** without it, a title banner on row 1 gets mistaken for the
column names — which is exactly why an accounting template can show
`Accounting GL Code...` / `Unnamed: 1` instead of `GL Code` / `Account Name`.

### 5.8 Why this lives in a pure module

`comparison_service.py` imports no FastAPI and no web code. That's deliberate:
it means the engine is unit-tested directly (`tests/test_comparison.py`
reproduces your Shubham/Rahul/Amit/Priya example and asserts every status), and
it could be reused by a command-line tool or a batch job without change.

---

## 6. The API endpoints

| Method | Path | What it does |
|--------|------|--------------|
| GET | `/api/health` | Liveness check (used by the UI's status badge) |
| POST | `/api/upload` | Upload one file; validates it; returns id + sheet/column metadata |
| GET | `/api/workbook/{id}/sheets` | List a file's sheets |
| GET | `/api/workbook/{id}/preview` | First N rows of a sheet |
| DELETE | `/api/workbook/{id}` | Remove an uploaded file |
| POST | `/api/compare` | Run the comparison; returns summary + all records |
| GET | `/api/compare/{id}` | Re-fetch a comparison |
| GET | `/api/compare/{id}/export` | Download the formatted `.xlsx` report |

You can see and try all of these live at **http://127.0.0.1:8000/docs** when the
backend is running — FastAPI generates that page automatically.

### Upload safety decisions (uploads are treated as untrusted)

- **Validated by content, not just extension.** A file named `.xlsx` must
  actually begin with the real ZIP signature (`PK\x03\x04`); `.xls` must begin
  with the OLE2 signature. A renamed text file is rejected with HTTP 422.
- **Size-limited** (default 25 MB, configurable) → rejected with HTTP 413.
- **Stored under a random UUID**, never the user-supplied filename → prevents
  path-traversal attacks.
- **Formulas are never executed** — pandas reads cached cell values, and macros
  are never run.

---

## 7. The report generator

File: `report_service.py`. Builds a multi-sheet workbook with openpyxl:
**Summary, All Differences, Missing, Newly Added, Moved, Modified, Duplicate
Records, Column Differences.** Each sheet has a styled frozen header row,
auto-filter enabled, sensible column widths, and the status column is
color-coded to match the on-screen palette. The Summary sheet includes the
generation timestamp and both file names.

**Decision — regenerate on demand:** the report isn't pre-built and stored. When
you click "Download report," the backend rebuilds it from the stored comparison
result. Simpler, always fresh, no stale files to clean up.

---

## 8. The frontend

### 8.1 One guided flow

`App.tsx` holds the whole screen as a small state machine: **upload two files →
configure the match → view results.** It's intentionally a single orchestrated
page (not a router with many URLs) because the task *is* one linear flow;
multiple routes would add complexity for no benefit at this size.

### 8.2 Component responsibilities

- **FileCard** — one upload box: drag-drop or click, shows name/size/sheets,
  lets you pick a sheet and remove the file.
- **ConfigPanel** — shows the columns the two files share and lets you pick the
  matching key (chips you toggle), plus the case/whitespace/position options. It
  also warns if the files share no columns.
- **SummaryCards** — the colored count tiles. Clicking one filters the table.
- **ResultsTable** — search by key, paginate (25/page), and click any row to
  expand a **side-by-side cell diff** with changed cells highlighted.

### 8.3 Decisions that keep the UI maintainable

- **`api.ts` is the only file that talks to the backend.** Every network call
  goes through it, so if the API changes you edit one file. It also turns
  backend error JSON into clean `Error` messages for the UI.
- **Types mirror the backend** (`types/comparison.ts`). Because TypeScript is in
  strict mode, if the backend's response shape and the frontend's expectation
  ever drift, the build fails loudly instead of breaking silently at runtime.
- **Color = meaning, consistently.** `lib/status.ts` is the single source for
  each status's label and color, used by both the cards and the table (and it
  matches the report's colors). Green=unchanged, blue=moved, orange=modified,
  yellow=moved+modified, red=missing, purple=added.
- **The `@/` alias** (`import ... from "@/components/..."`) means imports don't
  turn into `../../../` spaghetti.

### 8.4 The dev proxy

`vite.config.ts` proxies any request starting with `/api` to the backend at
`:8000`. So in development the browser only ever talks to `localhost:5173` and
there are **no cross-origin (CORS) headaches**. In production you'd point
`VITE_API_BASE` at the deployed backend instead.

---

## 9. Environment & setup decisions (specific to your machine)

A few choices were forced by what was (and wasn't) installed on this Windows PC:

- **Node.js was not installed** → installed Node LTS via
  `winget install OpenJS.NodeJS.LTS`. The frontend can't build without it.
  *Gotcha:* a terminal opened *before* that install won't see `node`/`npm` until
  you open a new terminal (or refresh its PATH). This bit us once; a fresh
  terminal fixes it.
- **PowerShell blocked the venv activation script** (`Activate.ps1`) due to the
  default execution policy. Two ways around it, both documented in the backend
  README:
  1. `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
     (one-time, standard, safe), **or**
  2. skip activation entirely and call the venv's Python directly:
     `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload`.
  We standardized on option 2 in examples because it needs no system change.

---

## 10. Known limitations & deliberate trade-offs

These are conscious choices for a local, single-user tool — not oversights:

- **State is in memory.** Uploaded files and comparison results live in the
  backend process. **Restarting uvicorn clears them** (past comparisons and
  their report links stop working). Fine for local use; for a shared/hosted
  version you'd add a database + object storage. This is the biggest thing to be
  aware of.
- **"Moved" is literal.** A record is "moved" if its row number differs. If you
  insert a row near the top, everything below shifts down and is reported as
  moved. That matches your spec's worked example, and you can switch it off with
  the "ignore row position" toggle.
- **No fuzzy matching yet.** `Shubham` vs `Shubam` are treated as two different
  records. Fuzzy *suggestions* are a planned feature (your Sprint 8) and were
  intentionally left out so the app never *guesses* that two records are the
  same.
- **Not yet built:** saved comparison configurations, browser (Playwright)
  tests, and Docker/deployment packaging. These are the remaining sprints.

---

## 11. How to run it (quick reference)

```powershell
# Terminal 1 — backend
cd "C:\Users\shubham.r\Desktop\excel compare\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload    # http://127.0.0.1:8000

# Terminal 2 — frontend
cd "C:\Users\shubham.r\Desktop\excel compare\frontend"
npm run dev                                                      # http://localhost:5173
```

Open **http://localhost:5173**, upload the two files in `samples/`, pick
**Name** as the key, and click **Compare**.

Run the backend tests any time with:

```powershell
cd "C:\Users\shubham.r\Desktop\excel compare\backend"
.\.venv\Scripts\python.exe -m pytest
```

---

## 12. How the "choose which row is the header" feature works

This is the feature that lets you tell the app *"my column titles are on Excel
row 5, not row 1."* Here's exactly how it was built, end to end — because it
touches every layer of the app and is a good example of how a change flows
through the whole stack.

### 12.1 The core trick: one pandas parameter

When pandas reads a sheet, it takes a `header=` argument — the **0-based** index
of the row to treat as the column names. Everything above that row is thrown
away, and the data is assumed to start on the row right below it:

```python
# backend/app/services/excel_service.py
df = pd.read_excel(path, sheet_name=sheet_name or 0, engine=engine,
                   header=header_row)   # header_row is 0-based
```

So "headers on Excel row 5" simply means `header=4`. That one parameter is the
whole engine of the feature; the rest is plumbing to let you *choose* it and to
keep everything else correct.

### 12.2 1-based for humans, 0-based for pandas

People count spreadsheet rows starting at **1** (Excel's row numbers). pandas
counts from **0**. To avoid confusing you, the app speaks **1-based**
everywhere you can see it (the box says "Header row (Excel)" and you type `5`),
and converts to pandas' 0-based index at the last moment:

```python
# backend/app/api/routes/compare.py  — subtract 1 right before pandas
df1 = excel_service.load_sheet(sf1.path, req.sheet_1, req.header_row_1 - 1)
```

The request schema also guards it with `ge=1` (must be at least row 1), so an
invalid value is rejected cleanly instead of crashing.

### 12.3 Keeping Excel row numbers honest

Here's the subtle part. If headers are on row 5, data starts on Excel row 6 —
but to pandas that first data row is index `0`. If the app naively reported
"row 0" or "row 2", the numbers wouldn't match what you see in Excel.

So the comparison engine is told the header row and adds the offset back:

```python
# backend/app/services/comparison_service.py
def _excel_row(df_index_pos, header_row=1):
    # data index 0, header on Excel row 5  ->  0 + 5 + 1 = Excel row 6
    return df_index_pos + header_row + 1
```

There's a second trap: spreadsheets often have **completely blank padding rows**.
The app drops those (`dropna(how="all")`) so they don't become phantom records —
**but it deliberately does _not_ renumber the remaining rows** (no
`reset_index`). That way each surviving row keeps its true original position, so
the Excel row numbers it reports still line up with your file even after blanks
are removed.

### 12.4 Letting you *see* the right answer while you pick

A number box is useless if you can't tell when it's correct. So when you change
the header row (or the sheet), the UI immediately asks the backend *"with this
header row, what columns do you see?"* and shows them back to you:

```
You type a number ─► React effect fires ─► GET /api/workbook/{id}/preview?header_row=N
                                                     │
                            backend reads with that header ─► returns the column names
                                                     │
                      the card lists them; names like "Unnamed: 3" are shown amber
```

The React side (in `App.tsx`) does this with an *effect* that re-runs whenever
the file, sheet, or header row changes:

```tsx
useEffect(() => {
  api.preview(file1.file_id, sheet1, headerRow1)
     .then((p) => setCols1(p.columns));   // show the detected columns
}, [file1, sheet1, headerRow1]);
```

Two nice touches fall out of this:
- **`Unnamed: N` columns are highlighted amber.** When pandas reads the wrong
  row as the header, the empty cells become `Unnamed: 0`, `Unnamed: 1`, … — a
  dead giveaway that the header row is wrong, so the app flags them for you.
- **Stale selections are cleaned up.** If you'd already picked a matching key and
  then change the header row so that column no longer exists, a small effect
  drops the now-invalid key automatically instead of sending a broken request.

### 12.5 Why it's a per-file setting

The two files you compare can have their banners/headers on **different** rows,
so the header row is stored and sent **separately for each file**
(`header_row_1`, `header_row_2`) rather than as one shared value. One file can be
"headers on row 5" while the other is "headers on row 3" — the app handles both
in the same comparison.

### 12.6 The layers it touched (a map of the change)

To add this one feature, each layer did its own small job — a good illustration
of the "thin routes, fat services, typed everywhere" design:

| Layer | File | What it added |
|-------|------|---------------|
| UI control | `components/FileCard.tsx` | The "Header row" number box + the detected-columns list |
| UI state/flow | `App.tsx` | Holds the header row, fetches columns on change, cleans stale keys |
| API client | `services/api.ts` | `preview(fileId, sheet, headerRow)` call |
| Types | `types/comparison.ts` | `header_row_1/2` on the request; `PreviewResponse` |
| Route | `api/routes/upload.py`, `compare.py` | Accept the header row, convert 1→0-based |
| Schema | `schemas/comparison.py` | Validate `header_row >= 1` |
| Excel read | `services/excel_service.py` | Pass `header=` to pandas; drop blank rows safely |
| Engine | `services/comparison_service.py` | Offset Excel row numbers by the header row |
| Tests | `tests/test_comparison.py` | A banner-style workbook asserting correct columns + row numbers |

That's the whole feature: a single pandas parameter at the bottom, wrapped in
enough plumbing to let you choose it safely and *see* that you chose right.
