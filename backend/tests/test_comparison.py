"""Comparison engine tests, including the spec's worked example."""

from __future__ import annotations

import pandas as pd

from app.services.comparison_service import (
    CompareOptions,
    Status,
    compare_dataframes,
)


def _spec_example():
    df1 = pd.DataFrame([
        {"Name": "Shubham", "Department": "IT", "Salary": 50000},
        {"Name": "Rahul", "Department": "HR", "Salary": 40000},
        {"Name": "Amit", "Department": "Finance", "Salary": 45000},
    ])
    df2 = pd.DataFrame([
        {"Name": "Rahul", "Department": "HR", "Salary": 40000},
        {"Name": "Priya", "Department": "Marketing", "Salary": 35000},
        {"Name": "Shubham", "Department": "IT", "Salary": 55000},
    ])
    return df1, df2


def _by_name(result):
    return {r.key: r for r in result.records}


def test_spec_example_statuses():
    df1, df2 = _spec_example()
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    recs = _by_name(result)

    # Shubham: row 2 -> row 4 (Excel rows), salary changed -> Moved + Modified
    assert recs["shubham"].status == Status.MOVED_MODIFIED
    assert recs["shubham"].row1 == 2
    assert recs["shubham"].row2 == 4
    salary_change = [c for c in recs["shubham"].changes if c.column == "Salary"][0]
    assert salary_change.old == 50000
    assert salary_change.new == 55000

    # Rahul: row 3 -> row 2, no value change -> Moved
    assert recs["rahul"].status == Status.MOVED

    # Amit: only in file 1 -> Missing
    assert recs["amit"].status == Status.MISSING
    assert recs["amit"].row2 is None

    # Priya: only in file 2 -> Added
    assert recs["priya"].status == Status.ADDED
    assert recs["priya"].row1 is None


def test_summary_counts():
    df1, df2 = _spec_example()
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    s = result.summary
    assert s.total_1 == 3
    assert s.total_2 == 3
    assert s.moved_modified == 1
    assert s.moved == 1
    assert s.missing == 1
    assert s.added == 1


def test_identical_files_all_unchanged():
    df1, _ = _spec_example()
    result = compare_dataframes(df1.copy(), df1.copy(),
                                CompareOptions(key_columns=["Name"]))
    assert result.summary.unchanged == 3
    assert all(r.status == Status.UNCHANGED for r in result.records)


def test_modified_only_when_position_same():
    df1 = pd.DataFrame([{"Name": "Shubham", "Salary": 50000}])
    df2 = pd.DataFrame([{"Name": "Shubham", "Salary": 55000}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert result.records[0].status == Status.MODIFIED


def test_case_insensitive_key_matching():
    df1 = pd.DataFrame([{"Name": "Shubham", "Salary": 50000}])
    df2 = pd.DataFrame([{"Name": "SHUBHAM", "Salary": 50000}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert result.records[0].status == Status.UNCHANGED


def test_whitespace_and_numeric_normalization():
    df1 = pd.DataFrame([{"Name": "A", "Salary": 50000}])
    df2 = pd.DataFrame([{"Name": "A", "Salary": 50000.0}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert result.records[0].status == Status.UNCHANGED


def test_blank_not_treated_as_zero():
    df1 = pd.DataFrame([{"Name": "A", "Salary": None}])
    df2 = pd.DataFrame([{"Name": "A", "Salary": 0}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert result.records[0].status == Status.MODIFIED


def test_duplicate_keys_flagged():
    df1 = pd.DataFrame([
        {"Name": "A", "Salary": 1},
        {"Name": "A", "Salary": 2},
    ])
    df2 = pd.DataFrame([{"Name": "A", "Salary": 1}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert result.summary.duplicate_keys_1 == 1
    # one paired record + one unpaired (missing)
    statuses = sorted(r.status for r in result.records)
    assert Status.MISSING in statuses
    assert any(r.is_duplicate for r in result.records)


def test_composite_key():
    df1 = pd.DataFrame([{"First": "A", "Last": "B", "V": 1}])
    df2 = pd.DataFrame([{"First": "A", "Last": "B", "V": 2}])
    result = compare_dataframes(
        df1, df2, CompareOptions(key_columns=["First", "Last"])
    )
    assert result.records[0].status == Status.MODIFIED


def test_header_row_offset_banner():
    # Simulate a workbook where real headers are on Excel row 3 (banner above).
    # After load_sheet(header_row=2 i.e. 0-based), engine uses header_row_1=3.
    df1 = pd.DataFrame([
        {"Functionality": "Advance Payment", "GL Code": 11300100},
        {"Functionality": "CGST Input", "GL Code": 11100101},
    ])
    df2 = pd.DataFrame([
        {"Functionality": "Advance Payment", "GL Code": 331},  # changed
        {"Functionality": "CGST Input", "GL Code": 11100101},
    ])
    result = compare_dataframes(
        df1, df2,
        CompareOptions(key_columns=["Functionality"], header_row_1=3,
                       header_row_2=3),
    )
    recs = {r.key: r for r in result.records}
    # Data row 0 with header on Excel row 3 => Excel row 4.
    assert recs["advance payment"].row1 == 4
    assert recs["advance payment"].status == Status.MODIFIED
    gl = recs["advance payment"].changes[0]
    assert gl.column == "GL Code"


def test_column_differences():
    df1 = pd.DataFrame([{"Name": "A", "Old": 1}])
    df2 = pd.DataFrame([{"Name": "A", "New": 2}])
    result = compare_dataframes(df1, df2, CompareOptions(key_columns=["Name"]))
    assert "Old" in result.columns.only_in_1
    assert "New" in result.columns.only_in_2
