"""统一导出 Excel（.xlsx）响应。"""
from io import BytesIO
from typing import Iterable, Sequence
from urllib.parse import quote

from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


def xlsx_response(
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
    filename: str,
    sheet_name: str = "数据",
    text_columns: Sequence[int] = (),
    sample_rows: int = 0,
) -> Response:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(list(headers))

    header_fill = PatternFill("solid", fgColor="F2F3F5")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="2B2E31")
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"

    for index, row in enumerate(rows, start=2):
        ws.append(["" if value is None else value for value in row])
        if sample_rows and index <= sample_rows + 1:
            for cell in ws[index]:
                cell.font = Font(italic=True, color="9A9EA3")

    for col_index in range(1, len(headers) + 1):
        letter = ws.cell(row=1, column=col_index).column_letter
        ws.column_dimensions[letter].width = 24 if (col_index - 1) in text_columns else 18

    for col_index in text_columns:
        letter = ws.cell(row=1, column=col_index + 1).column_letter
        for cell in ws[letter][1:]:
            cell.number_format = "@"

    buf = BytesIO()
    wb.save(buf)
    encoded = quote(filename)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=export.xlsx; filename*=UTF-8''{encoded}"},
    )
