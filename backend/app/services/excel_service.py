"""Reading & validating uploaded Excel workbooks and CSV/TSV files.

Treats uploaded files as untrusted: validates by content (not just extension),
never evaluates formulas (reads cached values), and never runs macros.

CSV/TSV files have no sheets, so they are presented as a single sheet named
``CSV``. Values are read as text to preserve identifiers that look numeric
(PAN, GST, phone, account numbers, leading zeros); the comparison engine still
normalizes numeric-looking strings so a CSV ``"50000"`` matches an Excel 50000.
"""

from __future__ import annotations

import csv as _csv
import math
import os
from dataclasses import dataclass, field
from io import StringIO
from typing import Any

import pandas as pd

from app.core.errors import UnsupportedFileError, ValidationError

# CSV-family extensions handled as a single-sheet table.
_CSV_EXTS = {".csv", ".tsv", ".txt"}
# The synthetic sheet name reported for a CSV/TSV file (it has no real sheets).
CSV_SHEET_NAME = "CSV"


@dataclass
class SheetMeta:
    name: str
    rows: int
    columns: list[str]


@dataclass
class WorkbookMeta:
    sheets: list[SheetMeta] = field(default_factory=list)


def _is_csv(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in _CSV_EXTS


def _engine_for(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xlsx":
        return "openpyxl"
    if ext == ".xls":
        return "xlrd"
    raise UnsupportedFileError(f"Unsupported file type: {ext}")


def _read_text(path: str) -> str:
    """Read a text file, trying the encodings real-world CSVs actually use."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
    # Last resort: never fail on decoding — replace undecodable bytes.
    with open(path, "rb") as fh:
        return fh.read().decode("latin-1", errors="replace")


def _sniff_sep(sample: str, ext: str) -> str:
    """Guess the delimiter. .tsv is always tab; otherwise sniff common ones."""
    if ext == ".tsv":
        return "\t"
    try:
        return _csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except _csv.Error:
        return ","


def _read_csv_df(path: str, header_row: int = 0) -> pd.DataFrame:
    """Read a CSV/TSV into a DataFrame. ``header_row`` is 0-based (rows above it
    are skipped), mirroring the Excel header-row handling."""
    text = _read_text(path)
    if not text.strip():
        raise ValidationError("The CSV file is empty.")
    sep = _sniff_sep(text[:8192], os.path.splitext(path)[1].lower())
    try:
        df = pd.read_csv(
            StringIO(text),
            header=header_row,
            sep=sep,
            dtype=object,            # keep values as text (preserve identifiers)
            keep_default_na=True,    # blanks -> NaN (so dropna/blank logic works)
            skip_blank_lines=False,  # keep row positions; empties dropped below
            engine="python",         # tolerant of ragged/quoted rows
        )
    except Exception as exc:  # noqa: BLE001 - map any parse failure to 4xx
        raise ValidationError(
            "The CSV file could not be parsed. Check the delimiter and that "
            "the header row is set correctly."
        ) from exc
    return df


def read_workbook_meta(path: str) -> WorkbookMeta:
    """List sheets with row counts and column names. Validates the file
    actually parses (catches corrupt files). A CSV/TSV is one synthetic sheet."""
    if _is_csv(path):
        df = _read_csv_df(path).dropna(how="all")
        return WorkbookMeta(sheets=[SheetMeta(
            name=CSV_SHEET_NAME, rows=int(len(df)),
            columns=[str(c) for c in df.columns])])

    engine = _engine_for(path)
    try:
        xls = pd.ExcelFile(path, engine=engine)
    except Exception as exc:  # noqa: BLE001 - map any parse failure to 4xx
        raise ValidationError(
            "The file could not be read as a valid Excel workbook. "
            "It may be corrupted or not a real spreadsheet."
        ) from exc

    meta = WorkbookMeta()
    if not xls.sheet_names:
        raise ValidationError("The workbook contains no sheets.")

    for name in xls.sheet_names:
        df = xls.parse(name, nrows=0)  # header only -> cheap
        full = xls.parse(name)
        meta.sheets.append(
            SheetMeta(name=name, rows=len(full),
                      columns=[str(c) for c in df.columns])
        )
    return meta


def load_sheet(path: str, sheet_name: str | None = None,
               header_row: int = 0) -> pd.DataFrame:
    """Load a single sheet as a DataFrame (cached values only).

    ``header_row`` is the 0-based index of the row holding the column headers;
    rows above it are ignored and data begins on the row after it. Use this for
    workbooks with title banners / multi-row headers before the real columns.

    For a CSV/TSV the ``sheet_name`` argument is ignored (there is only one).
    """
    if _is_csv(path):
        df = _read_csv_df(path, header_row)
        df = df.dropna(how="all")
        df.columns = [str(c) for c in df.columns]
        return df

    engine = _engine_for(path)
    try:
        df = pd.read_excel(path, sheet_name=sheet_name or 0, engine=engine,
                           header=header_row)
    except ValueError as exc:
        raise ValidationError(f"Sheet not found: {sheet_name!r}") from exc
    except Exception as exc:  # noqa: BLE001
        raise ValidationError("The sheet could not be read.") from exc
    # Drop fully empty rows (padding below banner headers). The index is kept
    # (NOT reset) so each remaining row still maps to its true Excel row number.
    df = df.dropna(how="all")
    # Normalize column names to strings.
    df.columns = [str(c) for c in df.columns]
    return df


def _looks_numeric(s: str) -> bool:
    try:
        float(s.replace(",", ""))
        return True
    except (ValueError, AttributeError):
        return False


def _header_score(values: list[Any]) -> float:
    """Heuristic 'how header-like is this row' score.

    A header row tends to be wide, mostly non-numeric text, and all-unique
    labels — unlike data rows (narrower per the header, more numbers, repeats)
    and banner/instruction rows (very few cells)."""
    cells = [str(v).strip() for v in values
             if v is not None and str(v).strip() != ""]
    n = len(cells)
    if n < 2:
        return -1.0
    non_numeric = sum(1 for s in cells if not _looks_numeric(s))
    uniq = len(set(s.casefold() for s in cells))
    frac_text = non_numeric / n
    frac_uniq = uniq / n
    # Width matters most; text-ness and uniqueness break ties.
    return n * (0.5 + frac_text) * (0.5 + frac_uniq)


def detect_header_row(path: str, sheet_name: str | None = None,
                      scan: int = 25) -> int:
    """Best-guess 0-based index of the row holding the column headers.

    Scans the first ``scan`` rows and picks the most header-like one, so files
    with blank/title/instruction rows above the real headers (common in
    accounting & ERP templates) work without the user counting rows."""
    rows: list[list[Any]] = []
    if _is_csv(path):
        text = _read_text(path)
        sep = _sniff_sep(text[:8192], os.path.splitext(path)[1].lower())
        reader = _csv.reader(StringIO(text), delimiter=sep)
        for i, row in enumerate(reader):
            if i >= scan:
                break
            rows.append(list(row))
    else:
        engine = _engine_for(path)
        try:
            raw = pd.read_excel(path, sheet_name=sheet_name or 0, engine=engine,
                                header=None, nrows=scan)
        except Exception:  # noqa: BLE001 - detection is best-effort
            return 0
        rows = raw.values.tolist()

    best_idx, best_score = 0, -1.0
    for i, row in enumerate(rows):
        score = _header_score(row)
        if score > best_score:
            best_score, best_idx = score, i
    return best_idx


def _safe_cell(value: Any) -> Any:
    """Coerce a cell to a native JSON-safe type so response serialization never
    fails on numpy/pandas scalars (np.int64, np.float64, Timestamp, NaN/Inf)."""
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.isoformat()
    # Unwrap numpy scalars (np.int64, np.float64, np.bool_, …) to Python.
    item = getattr(value, "item", None)
    if callable(item) and getattr(value, "ndim", None) == 0:
        try:
            value = value.item()
        except (ValueError, TypeError):
            return str(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(value) if value == int(value) else value
    if isinstance(value, str):
        return value
    return str(value)


def preview(path: str, sheet_name: str | None = None, limit: int = 10,
            header_row: int = 0) -> dict[str, Any]:
    df = load_sheet(path, sheet_name, header_row)
    head = df.head(limit)
    records = [
        {str(k): _safe_cell(v) for k, v in rec.items()}
        for rec in head.to_dict(orient="records")
    ]
    return {
        "columns": [str(c) for c in df.columns],
        "rows": records,
        "total_rows": int(len(df)),
    }
