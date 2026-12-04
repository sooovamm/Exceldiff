"""End-to-end API test: upload -> compare -> export, with real .xlsx files."""

from __future__ import annotations

import io

import pandas as pd
from fastapi.testclient import TestClient


def _xlsx_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


def _upload(client: TestClient, df: pd.DataFrame, name: str) -> str:
    resp = client.post(
        "/api/upload",
        files={"file": (name, _xlsx_bytes(df),
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["file_id"]


def test_full_flow(client: TestClient):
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

    id1 = _upload(client, df1, "file1.xlsx")
    id2 = _upload(client, df2, "file2.xlsx")

    # preview
    prev = client.get(f"/api/workbook/{id1}/preview")
    assert prev.status_code == 200
    assert prev.json()["total_rows"] == 3

    # compare
    resp = client.post("/api/compare", json={
        "file_id_1": id1, "file_id_2": id2, "key_columns": ["Name"],
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["summary"]["moved_modified"] == 1
    assert body["summary"]["missing"] == 1
    assert body["summary"]["added"] == 1

    cid = body["comparison_id"]

    # fetch again
    assert client.get(f"/api/compare/{cid}").status_code == 200

    # export
    exp = client.get(f"/api/compare/{cid}/export")
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith(
        "application/vnd.openxmlformats"
    )
    assert exp.content[:4] == b"PK\x03\x04"  # valid xlsx (zip) bytes


def test_reject_non_excel(client: TestClient):
    resp = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 415


def test_reject_fake_xlsx(client: TestClient):
    # .xlsx extension but not a real workbook -> content validation fails.
    resp = client.post(
        "/api/upload",
        files={"file": ("fake.xlsx", b"not a real excel file", "application/octet-stream")},
    )
    assert resp.status_code == 422


def test_compare_missing_key_column(client: TestClient):
    df = pd.DataFrame([{"Name": "A", "V": 1}])
    id1 = _upload(client, df, "a.xlsx")
    id2 = _upload(client, df, "b.xlsx")
    resp = client.post("/api/compare", json={
        "file_id_1": id1, "file_id_2": id2, "key_columns": ["DoesNotExist"],
    })
    assert resp.status_code == 422
