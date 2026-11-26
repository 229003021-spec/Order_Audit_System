import csv
from io import BytesIO, StringIO
from typing import Optional
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.services.pdf_service import generate_table_pdf


def export_report_csv(columns: list[str], rows: list[dict]) -> bytes:
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for r in rows:
        writer.writerow([r.get(col, "") for col in columns])
    return buf.getvalue().encode("utf-8")


def export_report_excel(
    title: str,
    columns: list[str],
    rows: list[dict],
    metadata: Optional[dict] = None,
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]

    start_row = 1
    if metadata:
        ws.append([f"{metadata.get('company_name', 'FactoryFlow')} (GSTIN: {metadata.get('company_gstin', '')})"])
        ws.append([
            f"Report: {title}",
            f"Period: {metadata.get('period_start', 'All')} to {metadata.get('period_end', 'All')}",
            f"Generated: {metadata.get('generated_at', '')}",
        ])
        ws.append([metadata.get("disclaimer", "")])
        ws.append([])
        start_row = 5

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append(columns)
    for cell in ws[start_row]:
        cell.fill = header_fill
        cell.font = header_font

    if rows:
        df = pd.DataFrame(rows)[columns]
        for row_vals in df.itertuples(index=False, name=None):
            ws.append(list(row_vals))

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def export_report_pdf(
    title: str,
    columns: list[str],
    rows: list[dict],
    metadata: Optional[dict] = None,
) -> bytes:
    full_title = title
    if metadata:
        full_title = (
            f"{title}<br/><font size='8'>{metadata.get('company_name', '')} | "
            f"GSTIN: {metadata.get('company_gstin', '')} | "
            f"Period: {metadata.get('period_start', 'All')} to {metadata.get('period_end', 'All')} | "
            f"Generated: {metadata.get('generated_at', '')}</font>"
        )
    table_rows = [[str(r.get(c, "")) for c in columns] for r in rows]
    return generate_table_pdf(full_title, columns, table_rows)
