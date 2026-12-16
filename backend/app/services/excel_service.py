from io import BytesIO
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


def build_excel_report(title: str, headers: list[str], rows: Iterable[list[str | float | int]]) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]

    ws.append([f"Nova 8515 — {title}"])
    ws["A1"].font = Font(bold=True, size=13, color="0F172A")
    ws.append([])
    ws.append(headers)

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in rows:
        ws.append(list(row))

    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 45)

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
