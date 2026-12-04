"""Generate two sample workbooks that demonstrate every status."""

from __future__ import annotations

import os

import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "samples")
os.makedirs(OUT, exist_ok=True)

df1 = pd.DataFrame([
    {"Name": "Shubham", "Department": "IT", "Salary": 50000},
    {"Name": "Rahul", "Department": "HR", "Salary": 40000},
    {"Name": "Amit", "Department": "Finance", "Salary": 45000},
    {"Name": "Neha", "Department": "Sales", "Salary": 42000},
])

df2 = pd.DataFrame([
    {"Name": "Rahul", "Department": "HR", "Salary": 40000},        # moved
    {"Name": "Priya", "Department": "Marketing", "Salary": 35000}, # added
    {"Name": "Shubham", "Department": "IT", "Salary": 55000},      # moved + modified
    {"Name": "Neha", "Department": "Sales", "Salary": 42000},      # unchanged position? row 4 both
])
# Amit is missing from df2.

p1 = os.path.join(OUT, "employees_v1.xlsx")
p2 = os.path.join(OUT, "employees_v2.xlsx")
df1.to_excel(p1, index=False)
df2.to_excel(p2, index=False)
print("Wrote:", os.path.abspath(p1))
print("Wrote:", os.path.abspath(p2))
