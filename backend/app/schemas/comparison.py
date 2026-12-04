"""Pydantic request/response schemas for upload & comparison endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ---- Upload ----
class SheetMetaOut(BaseModel):
    name: str
    rows: int
    columns: list[str]


class UploadResponse(BaseModel):
    file_id: str
    original_name: str
    size: int
    sheets: list[SheetMetaOut]


class PreviewResponse(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    total_rows: int


# ---- Compare ----
class ColumnOverride(BaseModel):
    """A user-declared link: File 1 column ``col1`` IS File 2 column ``col2``.

    Overrides the automatic name matcher so genuinely different spellings the
    fuzzy pass can't catch (e.g. ``GST IN Number*`` / ``data/GSTIN``) collapse
    into one logical column.
    """

    col1: str
    col2: str


class CompareRequest(BaseModel):
    file_id_1: str
    file_id_2: str
    sheet_1: str | None = None
    sheet_2: str | None = None
    key_columns: list[str] = Field(..., min_length=1)
    compare_columns: list[str] | None = None
    case_sensitive: bool = False
    trim_whitespace: bool = True
    ignore_row_position: bool = False
    # 1-based Excel row holding the headers in each file (default row 1).
    header_row_1: int = Field(default=1, ge=1)
    header_row_2: int = Field(default=1, ge=1)
    column_overrides: list[ColumnOverride] = []


class ColumnMapRequest(BaseModel):
    file_id_1: str
    file_id_2: str
    sheet_1: str | None = None
    sheet_2: str | None = None
    header_row_1: int = Field(default=1, ge=1)
    header_row_2: int = Field(default=1, ge=1)
    column_overrides: list[ColumnOverride] = []


class ColumnPairOut(BaseModel):
    col1: str
    col2: str
    score: float
    exact: bool
    manual: bool = False


class ColumnMapResponse(BaseModel):
    pairs: list[ColumnPairOut]
    only_in_1: list[str]
    only_in_2: list[str]


class CellChangeOut(BaseModel):
    column: str
    old: Any = None
    new: Any = None


class RecordOut(BaseModel):
    key: str
    status: str
    row1: int | None = None
    row2: int | None = None
    changes: list[CellChangeOut] = []
    is_duplicate: bool = False
    values1: dict[str, Any] = {}
    values2: dict[str, Any] = {}


class SummaryOut(BaseModel):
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


class ColumnDiffOut(BaseModel):
    only_in_1: list[str]
    only_in_2: list[str]
    common: list[str]


class CompareResponse(BaseModel):
    comparison_id: str
    summary: SummaryOut
    columns: ColumnDiffOut
    column_pairs: list[ColumnPairOut] = []
    warnings: list[str] = []
    records: list[RecordOut]
