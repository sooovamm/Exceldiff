"""Preview must emit JSON-safe values even with numeric/NaN/date columns."""

import datetime as dt

import pandas as pd

from app.services import excel_service


def test_preview_with_numeric_date_and_blank_columns(tmp_path):
    # Mirrors the real bug: an Excel sheet whose columns infer to int64/float64
    # /datetime once the right header row is used. Must not crash serializing.
    p = tmp_path / "w.xlsx"
    pd.DataFrame({
        "Vendor Code": [2000000004, 2000000005],   # -> int64
        "Amount": [100.5, float("nan")],            # -> float64 w/ NaN
        "Joined": [dt.date(2024, 1, 2), dt.date(2024, 3, 4)],
        "Name": ["Acme", "Beta"],
    }).to_excel(p, index=False)

    data = excel_service.preview(str(p))
    assert data["columns"][:2] == ["Vendor Code", "Amount"]
    row0, row1 = data["rows"][0], data["rows"][1]
    assert row0["Vendor Code"] == 2000000004        # native int
    assert isinstance(row0["Vendor Code"], int)
    assert row1["Amount"] is None                   # NaN -> None
    # Every value must be a JSON-native type.
    for row in data["rows"]:
        for v in row.values():
            assert v is None or isinstance(v, (bool, int, float, str))
