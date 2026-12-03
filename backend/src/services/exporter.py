from __future__ import annotations

import csv
import re
from io import BytesIO, StringIO
from typing import Any

from openpyxl import Workbook
from openpyxl.utils import get_column_letter


_XML_FORBIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def write_xlsx_cell(worksheet, row: int, column: int, value: Any) -> None:
    if isinstance(value, str):
        value = _XML_FORBIDDEN.sub(lambda match: f"\\u{ord(match[0]):04X}", value)
        cell = worksheet.cell(row=row, column=column, value=value)
        cell.data_type = "s"
    else:
        worksheet.cell(row=row, column=column, value=value)


def ordered_columns(rows: list[dict[str, Any]], columns: list[str] | None = None) -> list[str]:
    if columns:
        return columns
    seen: set[str] = set()
    out: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in seen:
                seen.add(key)
                out.append(key)
    return out


def to_csv_bytes(rows: list[dict[str, Any]], columns: list[str] | None, delimiter: str = ",") -> bytes:
    cols = ordered_columns(rows, columns)
    buffer = StringIO(newline="")
    buffer.write("\ufeff")
    writer = csv.DictWriter(buffer, fieldnames=cols, delimiter=delimiter[:1] or ",", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({c: _cell(row.get(c)) for c in cols})
    return buffer.getvalue().encode("utf-8")


def to_xlsx_bytes(rows: list[dict[str, Any]], columns: list[str] | None) -> bytes:
    cols = ordered_columns(rows, columns)
    wb = Workbook()
    ws = wb.active
    ws.title = "JSON Table"
    for column, heading in enumerate(cols, start=1):
        write_xlsx_cell(ws, 1, column, heading)
    for row_number, row in enumerate(rows, start=2):
        for column, heading in enumerate(cols, start=1):
            write_xlsx_cell(ws, row_number, column, _cell(row.get(heading)))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for idx, col in enumerate(cols, 1):
        max_len = min(max([len(str(col))] + [len(str(r.get(col, ""))) for r in rows[:500]]), 60)
        ws.column_dimensions[get_column_letter(idx)].width = max(10, max_len + 2)
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)
