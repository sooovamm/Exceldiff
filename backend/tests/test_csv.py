"""CSV/TSV ingestion tests."""

import pandas as pd
import pytest

from app.services import excel_service
from app.core.errors import ValidationError


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_comma_csv_is_single_sheet(tmp_path):
    p = _write(tmp_path / "a.csv", "Code,Name\nV1,Acme\nV2,Beta\n")
    meta = excel_service.read_workbook_meta(p)
    assert len(meta.sheets) == 1
    assert meta.sheets[0].name == "CSV"
    assert meta.sheets[0].rows == 2
    assert meta.sheets[0].columns == ["Code", "Name"]


def test_semicolon_delimiter_is_sniffed(tmp_path):
    p = _write(tmp_path / "b.csv", "Code;Name;Amt\nV1;Acme;100\n")
    df = excel_service.load_sheet(p)
    assert list(df.columns) == ["Code", "Name", "Amt"]
    assert df.iloc[0]["Name"] == "Acme"


def test_tsv_uses_tab(tmp_path):
    p = _write(tmp_path / "c.tsv", "Code\tName\nV1\tAcme\n")
    df = excel_service.load_sheet(p)
    assert list(df.columns) == ["Code", "Name"]


def test_identifiers_keep_leading_zeros_and_long_digits(tmp_path):
    # Values read as text so PAN/phone/account numbers aren't mangled.
    p = _write(tmp_path / "d.csv", "Code,Phone\n007,9821658185\n")
    df = excel_service.load_sheet(p)
    assert df.iloc[0]["Code"] == "007"
    assert df.iloc[0]["Phone"] == "9821658185"


def test_header_row_offset_for_csv(tmp_path):
    # A banner line before the real header (0-based header_row=1).
    p = _write(tmp_path / "e.csv", "Vendor Export,,\nCode,Name\nV1,Acme\n")
    df = excel_service.load_sheet(p, header_row=1)
    assert list(df.columns) == ["Code", "Name"]
    assert df.iloc[0]["Code"] == "V1"


def test_blank_rows_dropped_but_index_preserved(tmp_path):
    p = _write(tmp_path / "f.csv", "Code,Name\nV1,Acme\n\nV2,Beta\n")
    df = excel_service.load_sheet(p)
    assert len(df) == 2
    assert list(df["Code"]) == ["V1", "V2"]


def test_empty_csv_rejected(tmp_path):
    p = _write(tmp_path / "g.csv", "   \n")
    with pytest.raises(ValidationError):
        excel_service.load_sheet(p)


def test_detect_header_row_skips_blank_banner(tmp_path):
    # Two blank lines, then the header, then data -> header on row 3 (index 2).
    p = _write(tmp_path / "h.csv", "\n\nCode,Name,Amount\nV1,Acme,100\nV2,Beta,200\n")
    assert excel_service.detect_header_row(p) == 2


def test_detect_header_row_plain_file_is_row_one(tmp_path):
    p = _write(tmp_path / "i.csv", "Code,Name\nV1,Acme\nV2,Beta\n")
    assert excel_service.detect_header_row(p) == 0
