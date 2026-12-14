from __future__ import annotations

import csv
import io
from typing import Any

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection in exported text fields."""
    if value is None:
        return ""
    s = str(value)
    if s.startswith(FORMULA_PREFIXES):
        return "'" + s
    return s


def rows_to_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([sanitize_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([
            row_val if isinstance(row_val, (int, float)) else sanitize_csv_cell(row_val)
            for row_val in row
        ])
    return buf.getvalue().encode("utf-8-sig")
