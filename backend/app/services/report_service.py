"""Generate a formatted multi-sheet Excel report from a ComparisonResult."""

from __future__ import annotations

import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.services.comparison_service import ComparisonResult, Status

_HEADER_FILL = PatternFill("solid", fgColor="1F2937")
_HEADER_FONT = Font(color="FFFFFF", bold=True)

_STATUS_FILL = {
    Status.UNCHANGED: PatternFill("solid", fgColor="DCFCE7"),
    Status.MOVED: PatternFill("solid", fgColor="DBEAFE"),
    Status.MODIFIED: PatternFill("solid", fgColor="FFEDD5"),
    Status.MOVED_MODIFIED: PatternFill("solid", fgColor="FEF9C3"),
    Status.MISSING: PatternFill("solid", fgColor="FEE2E2"),
    Status.ADDED: PatternFill("solid", fgColor="EDE9FE"),
}

_STATUS_LABEL = {
    Status.UNCHANGED: "Unchanged",
    Status.MOVED: "Moved",
    Status.MODIFIED: "Modified",
    Status.MOVED_MODIFIED: "Moved + Modified",
    Status.MISSING: "Missing",
    Status.ADDED: "Added",
}


def _style_header(ws: Worksheet, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"
    if ncols:
        ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}1"


def _autosize(ws: Worksheet, headers: list[str]) -> None:
    for i, h in enumerate(headers, start=1):
        letter = get_column_letter(i)
        longest = len(str(h))
        for row in ws.iter_rows(min_col=i, max_col=i, min_row=2):
            v = row[0].value
            if v is not None:
                longest = max(longest, len(str(v)))
        ws.column_dimensions[letter].width = min(max(longest + 2, 10), 50)


def _write_table(ws: Worksheet, headers: list[str], rows: list[list]) -> None:
    ws.append(headers)
    for r in rows:
        ws.append(r)
    _style_header(ws, len(headers))
    _autosize(ws, headers)


def build_report(result: ComparisonResult, *, file1_name: str,
                 file2_name: str) -> bytes:
    wb = Workbook()

    # --- Summary ---
    ws = wb.active
    ws.title = "Summary"
    s = result.summary
    ws.append(["ExcelDiff — Comparison Report"])
    ws["A1"].font = Font(size=14, bold=True)
    ws.append(["Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    ws.append(["File 1", file1_name])
    ws.append(["File 2", file2_name])
    ws.append([])
    ws.append(["Metric", "Count"])
    hdr_row = ws.max_row
    metrics = [
        ("Total records — File 1", s.total_1),
        ("Total records — File 2", s.total_2),
        ("Unchanged", s.unchanged),
        ("Moved", s.moved),
        ("Modified", s.modified),
        ("Moved + Modified", s.moved_modified),
        ("Missing (File 1 only)", s.missing),
        ("Added (File 2 only)", s.added),
        ("Duplicate keys — File 1", s.duplicate_keys_1),
        ("Duplicate keys — File 2", s.duplicate_keys_2),
    ]
    for m in metrics:
        ws.append(list(m))
    for c in (1, 2):
        cell = ws.cell(row=hdr_row, column=c)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 16

    # --- All Differences ---
    changed = [r for r in result.records if r.status != Status.UNCHANGED]
    ws = wb.create_sheet("All Differences")
    rows = []
    for r in changed:
        rows.append([
            r.key.replace("␟", " | "),
            _STATUS_LABEL[r.status],
            r.row1, r.row2,
            ", ".join(c.column for c in r.changes),
            "; ".join(f"{c.column}: {c.old!r}" for c in r.changes),
            "; ".join(f"{c.column}: {c.new!r}" for c in r.changes),
            "Yes" if r.is_duplicate else "",
        ])
    _write_table(ws, ["Key", "Status", "Row (F1)", "Row (F2)",
                       "Changed Columns", "Old Values", "New Values",
                       "Duplicate"], rows)
    # color status column
    for i, r in enumerate(changed, start=2):
        ws.cell(row=i, column=2).fill = _STATUS_FILL[r.status]

    # --- per-status sheets ---
    def status_sheet(title: str, statuses: set[Status]) -> None:
        subset = [r for r in result.records if r.status in statuses]
        sheet = wb.create_sheet(title)
        rws = [[
            r.key.replace("␟", " | "), _STATUS_LABEL[r.status],
            r.row1, r.row2,
            "; ".join(f"{c.column}: {c.old!r} -> {c.new!r}" for c in r.changes),
        ] for r in subset]
        _write_table(sheet, ["Key", "Status", "Row (F1)", "Row (F2)",
                             "Changes"], rws)

    status_sheet("Missing Records", {Status.MISSING})
    status_sheet("Newly Added", {Status.ADDED})
    status_sheet("Moved Records", {Status.MOVED, Status.MOVED_MODIFIED})
    status_sheet("Modified Records", {Status.MODIFIED, Status.MOVED_MODIFIED})

    # --- Duplicates ---
    dups = [r for r in result.records if r.is_duplicate]
    ws = wb.create_sheet("Duplicate Records")
    _write_table(ws, ["Key", "Status", "Row (F1)", "Row (F2)"],
                 [[r.key.replace("␟", " | "), _STATUS_LABEL[r.status],
                   r.row1, r.row2] for r in dups])

    # --- Column Differences ---
    ws = wb.create_sheet("Column Differences")
    col_rows = [["Only in File 1", c] for c in result.columns.only_in_1]
    col_rows += [["Only in File 2", c] for c in result.columns.only_in_2]
    col_rows += [["In both", c] for c in result.columns.common]
    _write_table(ws, ["Where", "Column"], col_rows)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
