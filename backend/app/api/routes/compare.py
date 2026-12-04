"""Comparison & export endpoints (Sprints 4-7)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.core.errors import NotFoundError, ValidationError
from app.schemas.comparison import (
    CellChangeOut,
    ColumnDiffOut,
    ColumnMapRequest,
    ColumnMapResponse,
    ColumnPairOut,
    CompareRequest,
    CompareResponse,
    RecordOut,
    SummaryOut,
)
from app.services import column_matcher, excel_service, report_service, storage
from app.services.comparison_service import (
    CompareOptions,
    ComparisonResult,
    compare_dataframes,
)

router = APIRouter(tags=["compare"])


@dataclass
class _StoredComparison:
    result: ComparisonResult
    file1_name: str
    file2_name: str
    column_pairs: list[tuple[str, str, float]]
    manual_pairs: set[tuple[str, str]]


_RESULTS: dict[str, _StoredComparison] = {}


def _overrides(req: CompareRequest | ColumnMapRequest) -> list[tuple[str, str]]:
    return [(o.col1, o.col2) for o in req.column_overrides]


def _pair_outs(
    pairs: list[tuple[str, str, float]], manual: set[tuple[str, str]]
) -> list[ColumnPairOut]:
    return [
        ColumnPairOut(
            col1=c1,
            col2=c2,
            score=round(float(sc), 3),
            exact=sc >= 0.999,
            manual=(c1, c2) in manual,
        )
        for c1, c2, sc in pairs
    ]


def _run(req: CompareRequest) -> _StoredComparison:
    sf1 = storage.get(req.file_id_1)
    sf2 = storage.get(req.file_id_2)
    if not sf1 or not sf2:
        raise NotFoundError("One or both uploaded files were not found or expired.")

    # Pydantic header rows are 1-based Excel rows; pandas header is 0-based.
    df1 = excel_service.load_sheet(sf1.path, req.sheet_1, req.header_row_1 - 1)
    df2 = excel_service.load_sheet(sf2.path, req.sheet_2, req.header_row_2 - 1)

    # Align columns that are the same field under cosmetically different names
    # (e.g. "GSTIN NUMBER" vs "Gst In Number"). User-supplied overrides win over
    # the automatic matcher. File 2 is renamed to File 1's spelling so the
    # engine treats matched columns as one logical column.
    overrides = _overrides(req)
    match = column_matcher.match_columns(
        list(df1.columns), list(df2.columns), overrides=overrides
    )
    rename = column_matcher.rename_map(match)
    if rename:
        # A manual override can point File 2's real column at a File 1 name that
        # also exists in File 2 as a separate (usually empty) column. Drop that
        # pre-existing namesake first, so the rename can't create a duplicate
        # column label.
        targets, sources = set(rename.values()), set(rename.keys())
        clashing = [c for c in df2.columns if c in targets and c not in sources]
        if clashing:
            df2 = df2.drop(columns=clashing)
        df2 = df2.rename(columns=rename)
        renamed = [f"{c2} → {c1}" for c2, c1 in rename.items()]
        shown = ", ".join(renamed[:6])
        more = f" (+{len(renamed) - 6} more)" if len(renamed) > 6 else ""
        warning_prefix = (
            f"Auto-matched {len(renamed)} column(s) with different names "
            f"between the files: {shown}{more}."
        )
    else:
        warning_prefix = None

    options = CompareOptions(
        key_columns=req.key_columns,
        compare_columns=req.compare_columns,
        case_sensitive=req.case_sensitive,
        trim_whitespace=req.trim_whitespace,
        ignore_row_position=req.ignore_row_position,
        header_row_1=req.header_row_1,
        header_row_2=req.header_row_2,
    )
    try:
        result = compare_dataframes(df1, df2, options)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    if warning_prefix:
        result.warnings.insert(0, warning_prefix)

    return _StoredComparison(
        result, sf1.original_name, sf2.original_name, match.pairs, set(overrides)
    )


def _to_response(comparison_id: str, stored: _StoredComparison) -> CompareResponse:
    r = stored.result
    s = r.summary
    return CompareResponse(
        comparison_id=comparison_id,
        summary=SummaryOut(**s.__dict__),
        columns=ColumnDiffOut(**r.columns.__dict__),
        column_pairs=_pair_outs(stored.column_pairs, stored.manual_pairs),
        warnings=r.warnings,
        records=[
            RecordOut(
                key=str(rec.key.replace("␟", " | ")),
                status=rec.status.value,
                row1=int(rec.row1) if rec.row1 is not None else None,
                row2=int(rec.row2) if rec.row2 is not None else None,
                changes=[CellChangeOut(column=c.column, old=c.old, new=c.new)
                         for c in rec.changes],
                is_duplicate=rec.is_duplicate,
                values1=rec.values1,
                values2=rec.values2,
            )
            for rec in r.records
        ],
    )


@router.post("/column-map", response_model=ColumnMapResponse)
async def column_map(req: ColumnMapRequest) -> ColumnMapResponse:
    """Preview how the two files' columns align, before comparing.

    Lets the UI offer a matching key built from File 1's column names even when
    File 2 spells them differently, and show the user exactly what was paired.
    """
    sf1 = storage.get(req.file_id_1)
    sf2 = storage.get(req.file_id_2)
    if not sf1 or not sf2:
        raise NotFoundError("One or both uploaded files were not found or expired.")

    cols1 = excel_service.load_sheet(sf1.path, req.sheet_1, req.header_row_1 - 1).columns
    cols2 = excel_service.load_sheet(sf2.path, req.sheet_2, req.header_row_2 - 1).columns
    overrides = _overrides(req)
    match = column_matcher.match_columns(
        [str(c) for c in cols1], [str(c) for c in cols2], overrides=overrides
    )
    return ColumnMapResponse(
        pairs=_pair_outs(match.pairs, set(overrides)),
        only_in_1=match.only_in_1,
        only_in_2=match.only_in_2,
    )


@router.post("/compare", response_model=CompareResponse)
async def compare(req: CompareRequest) -> CompareResponse:
    stored = _run(req)
    comparison_id = uuid.uuid4().hex
    _RESULTS[comparison_id] = stored
    return _to_response(comparison_id, stored)


@router.get("/compare/{comparison_id}", response_model=CompareResponse)
async def get_comparison(comparison_id: str) -> CompareResponse:
    stored = _RESULTS.get(comparison_id)
    if not stored:
        raise NotFoundError("Comparison not found or expired.")
    return _to_response(comparison_id, stored)


@router.get("/compare/{comparison_id}/export")
async def export(comparison_id: str) -> StreamingResponse:
    stored = _RESULTS.get(comparison_id)
    if not stored:
        raise NotFoundError("Comparison not found or expired.")
    data = report_service.build_report(
        stored.result, file1_name=stored.file1_name, file2_name=stored.file2_name
    )
    headers = {
        "Content-Disposition": f'attachment; filename="exceldiff_report_{comparison_id[:8]}.xlsx"'
    }
    return StreamingResponse(
        iter([data]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
