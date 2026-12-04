"""Core Excel comparison engine.

Pure Python / Pandas — no FastAPI imports — so it is fully unit-testable.

Matching philosophy (see docs/architecture.md):
  * Records are matched by a configurable KEY (one or more columns), never by
    row position.
  * Each matched record is classified independently on two axes:
      - position  -> moved?      (its data-row position changed)
      - values    -> modified?   (a compared column's value changed)
    so a record can be "Moved + Modified".
  * Duplicate keys are surfaced explicitly and paired by order of appearance;
    nothing is silently dropped.
  * Matching is dictionary/hash based -> ~O(n), not O(n^2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import math

import pandas as pd


class Status(str, Enum):
    UNCHANGED = "unchanged"
    MOVED = "moved"
    MODIFIED = "modified"
    MOVED_MODIFIED = "moved_modified"
    MISSING = "missing"  # in file 1 only
    ADDED = "added"      # in file 2 only


@dataclass
class CompareOptions:
    key_columns: list[str]
    compare_columns: list[str] | None = None  # None => all shared non-key cols
    case_sensitive: bool = False
    trim_whitespace: bool = True
    ignore_row_position: bool = False  # if True, "moved" is never reported
    # Excel row number (1-based) that holds the column headers in each file.
    # Data begins on the row immediately after. Default 1 (header on row 1).
    header_row_1: int = 1
    header_row_2: int = 1


@dataclass
class CellChange:
    column: str
    old: Any
    new: Any


@dataclass
class RecordResult:
    key: str
    status: Status
    row1: int | None  # original Excel row number (1-based, header-aware)
    row2: int | None
    changes: list[CellChange] = field(default_factory=list)
    is_duplicate: bool = False
    values1: dict[str, Any] = field(default_factory=dict)
    values2: dict[str, Any] = field(default_factory=dict)


@dataclass
class ColumnDiff:
    only_in_1: list[str]
    only_in_2: list[str]
    common: list[str]


@dataclass
class ComparisonSummary:
    total_1: int
    total_2: int
    unchanged: int
    moved: int
    modified: int
    moved_modified: int
    missing: int
    added: int
    duplicate_keys_1: int
    duplicate_keys_2: int


@dataclass
class ComparisonResult:
    summary: ComparisonSummary
    columns: ColumnDiff
    records: list[RecordResult]
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# value normalization
# --------------------------------------------------------------------------- #

def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def _normalize(value: Any, *, case_sensitive: bool, trim: bool) -> str:
    """Return a canonical string used for EQUALITY comparison.

    Blank cells -> "" (never coerced to 0). Numbers compared numerically
    (50000 == 50000.0). Dates/timestamps compared by ISO value.
    """
    if _is_blank(value):
        return ""

    # Numbers: compare by numeric value, dropping trailing-zero noise.
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int,)):
        return str(int(value))
    if isinstance(value, float):
        if value == int(value):
            return str(int(value))
        return repr(value)

    # Dates / timestamps
    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    s = str(value)
    # A numeric-looking string -> normalize numerically too.
    stripped = s.strip()
    try:
        f = float(stripped.replace(",", ""))
        if f == int(f):
            return str(int(f))
        return repr(f)
    except (ValueError, TypeError):
        pass

    if trim:
        s = s.strip()
    if not case_sensitive:
        s = s.casefold()
    return s


def _display(value: Any) -> Any:
    """JSON-safe display value (blanks shown as None).

    Always returns a native Python/JSON type: None, bool, int, float, str, or a
    list of those. This guards the API response against numpy/pandas scalar
    types, arrays, NaN/Inf, and anything else an untrusted spreadsheet cell may
    contain, so response serialization can never fail on exotic cell values.
    """
    if _is_blank(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    # Unwrap numpy scalars (np.int64, np.float64, np.bool_, ...) to Python.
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

    # Arrays / lists / tuples (e.g. duplicate column labels) -> list of safe values.
    if isinstance(value, (list, tuple)):
        return [_display(v) for v in value]
    if hasattr(value, "tolist"):
        try:
            return [_display(v) for v in value.tolist()]
        except (ValueError, TypeError):
            return str(value)

    # Fallback: stringify anything else so the response is always serializable.
    return str(value)


def _build_key(row: pd.Series, key_columns: list[str], *, case_sensitive: bool,
               trim: bool) -> str:
    parts = [
        _normalize(row.get(col), case_sensitive=case_sensitive, trim=trim)
        for col in key_columns
    ]
    return "␟".join(parts)  # unit-separator keeps composite keys unambiguous


def _excel_row(df_index_pos: int, header_row: int = 1) -> int:
    """Original Excel row number. Data begins on the row after the header, so
    data position 0 maps to Excel row ``header_row + 1``."""
    return df_index_pos + header_row + 1


# --------------------------------------------------------------------------- #
# engine
# --------------------------------------------------------------------------- #

def compare_dataframes(
    df1: pd.DataFrame, df2: pd.DataFrame, options: CompareOptions
) -> ComparisonResult:
    warnings: list[str] = []

    cols1 = list(df1.columns)
    cols2 = list(df2.columns)
    common = [c for c in cols1 if c in cols2]
    columns = ColumnDiff(
        only_in_1=[c for c in cols1 if c not in cols2],
        only_in_2=[c for c in cols2 if c not in cols1],
        common=common,
    )

    # Validate key columns exist in both.
    missing_keys = [
        c for c in options.key_columns if c not in cols1 or c not in cols2
    ]
    if missing_keys:
        raise ValueError(
            f"Key column(s) not present in both files: {', '.join(missing_keys)}"
        )

    # Determine which columns to compare.
    if options.compare_columns:
        compare_cols = [c for c in options.compare_columns if c in common]
    else:
        compare_cols = [c for c in common if c not in options.key_columns]

    cs = options.case_sensitive
    trim = options.trim_whitespace

    def index_rows(df: pd.DataFrame) -> dict[str, list[tuple[int, pd.Series]]]:
        # Use the DataFrame's own index (0-based from the header row) so that
        # Excel row numbers stay accurate even after blank rows were dropped.
        idx: dict[str, list[tuple[int, pd.Series]]] = {}
        for original_index, row in df.iterrows():
            key = _build_key(row, options.key_columns, case_sensitive=cs, trim=trim)
            idx.setdefault(key, []).append((int(original_index), row))
        return idx

    index1 = index_rows(df1)
    index2 = index_rows(df2)

    dup_keys_1 = sum(1 for v in index1.values() if len(v) > 1)
    dup_keys_2 = sum(1 for v in index2.values() if len(v) > 1)
    if dup_keys_1:
        warnings.append(f"{dup_keys_1} duplicate key(s) in File 1 — paired by order of appearance.")
    if dup_keys_2:
        warnings.append(f"{dup_keys_2} duplicate key(s) in File 2 — paired by order of appearance.")

    records: list[RecordResult] = []
    counts = {s: 0 for s in Status}

    all_keys = list(index1.keys()) + [k for k in index2.keys() if k not in index1]

    for key in all_keys:
        rows1 = index1.get(key, [])
        rows2 = index2.get(key, [])
        is_dup = len(rows1) > 1 or len(rows2) > 1
        paired = min(len(rows1), len(rows2))

        for i in range(paired):
            pos1, r1 = rows1[i]
            pos2, r2 = rows2[i]
            row1 = _excel_row(pos1, options.header_row_1)
            row2 = _excel_row(pos2, options.header_row_2)

            changes: list[CellChange] = []
            for col in compare_cols:
                n1 = _normalize(r1.get(col), case_sensitive=cs, trim=trim)
                n2 = _normalize(r2.get(col), case_sensitive=cs, trim=trim)
                if n1 != n2:
                    changes.append(CellChange(col, _display(r1.get(col)), _display(r2.get(col))))

            moved = (row1 != row2) and not options.ignore_row_position
            modified = len(changes) > 0

            if moved and modified:
                status = Status.MOVED_MODIFIED
            elif moved:
                status = Status.MOVED
            elif modified:
                status = Status.MODIFIED
            else:
                status = Status.UNCHANGED
            counts[status] += 1

            records.append(RecordResult(
                key=key, status=status, row1=row1, row2=row2, changes=changes,
                is_duplicate=is_dup,
                values1={c: _display(r1.get(c)) for c in cols1},
                values2={c: _display(r2.get(c)) for c in cols2},
            ))

        # Unpaired extras
        for i in range(paired, len(rows1)):
            pos1, r1 = rows1[i]
            counts[Status.MISSING] += 1
            records.append(RecordResult(
                key=key, status=Status.MISSING,
                row1=_excel_row(pos1, options.header_row_1), row2=None,
                is_duplicate=is_dup,
                values1={c: _display(r1.get(c)) for c in cols1},
            ))
        for i in range(paired, len(rows2)):
            pos2, r2 = rows2[i]
            counts[Status.ADDED] += 1
            records.append(RecordResult(
                key=key, status=Status.ADDED, row1=None,
                row2=_excel_row(pos2, options.header_row_2),
                is_duplicate=is_dup,
                values2={c: _display(r2.get(c)) for c in cols2},
            ))

    summary = ComparisonSummary(
        total_1=len(df1),
        total_2=len(df2),
        unchanged=counts[Status.UNCHANGED],
        moved=counts[Status.MOVED],
        modified=counts[Status.MODIFIED],
        moved_modified=counts[Status.MOVED_MODIFIED],
        missing=counts[Status.MISSING],
        added=counts[Status.ADDED],
        duplicate_keys_1=dup_keys_1,
        duplicate_keys_2=dup_keys_2,
    )

    return ComparisonResult(summary=summary, columns=columns, records=records,
                            warnings=warnings)
