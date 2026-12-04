"""Upload & workbook inspection endpoints (Sprint 2)."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.config import Settings, get_settings
from app.core.errors import (
    FileTooLargeError,
    NotFoundError,
    UnsupportedFileError,
    ValidationError,
)
from app.schemas.comparison import (
    PreviewResponse,
    SheetMetaOut,
    UploadResponse,
)
from app.services import excel_service, storage

router = APIRouter(tags=["upload"])

# Magic byte signatures: xlsx is a ZIP (PK\x03\x04); xls is an OLE2 compound file.
_XLSX_MAGIC = b"PK\x03\x04"
_XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_TEXT_EXTS = {".csv", ".tsv"}


def _decodes_as_text(head: bytes) -> bool:
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            head.decode(enc)
            return True
        except UnicodeDecodeError:
            continue
    return False


def _validate_content(data: bytes, ext: str) -> None:
    """Validate by content, not just extension."""
    if ext == ".xlsx" and not data.startswith(_XLSX_MAGIC):
        raise ValidationError("File does not look like a valid .xlsx workbook.")
    if ext == ".xls" and not data.startswith(_XLS_MAGIC):
        raise ValidationError("File does not look like a valid .xls workbook.")
    if ext in _TEXT_EXTS:
        # CSV/TSV is plain text (no magic bytes). Reject an Excel file that was
        # merely renamed, and confirm the bytes are decodable text.
        if data.startswith(_XLSX_MAGIC) or data.startswith(_XLS_MAGIC):
            raise ValidationError(
                "This looks like an Excel file, not a text CSV. Re-save it as "
                "CSV (comma-separated) first, or upload it as .xlsx."
            )
        head = data[:4096]
        if b"\x00" in head:
            raise ValidationError("This does not look like a valid text CSV file.")
        if not _decodes_as_text(head):
            raise ValidationError("The CSV file is not valid text (bad encoding).")


@router.post("/upload", response_model=UploadResponse)
async def upload(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    name = file.filename or "upload"
    ext = os.path.splitext(name)[1].lower()
    if ext not in settings.allowed_extensions:
        raise UnsupportedFileError(
            f"Unsupported file type {ext!r}. Allowed: "
            f"{', '.join(settings.allowed_extensions)}"
        )

    data = await file.read()
    if len(data) == 0:
        raise ValidationError("The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        mb = settings.max_upload_bytes / (1024 * 1024)
        raise FileTooLargeError(f"File exceeds the {mb:.0f} MB limit.")

    _validate_content(data, ext)

    stored = storage.save_bytes(name, data, ext)
    try:
        meta = excel_service.read_workbook_meta(stored.path)
    except (ValidationError, UnsupportedFileError):
        storage.remove(stored.file_id)  # don't keep unreadable files
        raise

    if all(sheet.rows == 0 for sheet in meta.sheets):
        # Allow but warn via empty sheets; a fully empty workbook is invalid.
        pass

    return UploadResponse(
        file_id=stored.file_id,
        original_name=stored.original_name,
        size=stored.size,
        sheets=[SheetMetaOut(name=s.name, rows=s.rows, columns=s.columns)
                for s in meta.sheets],
    )


@router.get("/workbook/{file_id}/sheets", response_model=list[SheetMetaOut])
async def sheets(file_id: str) -> list[SheetMetaOut]:
    sf = storage.get(file_id)
    if not sf:
        raise NotFoundError("Uploaded file not found or expired.")
    meta = excel_service.read_workbook_meta(sf.path)
    return [SheetMetaOut(name=s.name, rows=s.rows, columns=s.columns)
            for s in meta.sheets]


@router.get("/workbook/{file_id}/detect-header")
async def detect_header(
    file_id: str,
    sheet: str | None = Query(default=None),
) -> dict[str, int]:
    """Auto-detect the 1-based Excel row that holds the column headers."""
    sf = storage.get(file_id)
    if not sf:
        raise NotFoundError("Uploaded file not found or expired.")
    idx0 = excel_service.detect_header_row(sf.path, sheet)
    return {"header_row": idx0 + 1}  # 1-based for the UI


@router.get("/workbook/{file_id}/preview", response_model=PreviewResponse)
async def preview(
    file_id: str,
    sheet: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=100),
    header_row: int = Query(default=1, ge=1,
                            description="1-based Excel row holding the headers"),
) -> PreviewResponse:
    sf = storage.get(file_id)
    if not sf:
        raise NotFoundError("Uploaded file not found or expired.")
    data = excel_service.preview(sf.path, sheet, limit, header_row - 1)
    return PreviewResponse(**data)


@router.delete("/workbook/{file_id}")
async def delete_upload(file_id: str) -> dict[str, bool]:
    removed = storage.remove(file_id)
    if not removed:
        raise NotFoundError("Uploaded file not found.")
    return {"deleted": True}
