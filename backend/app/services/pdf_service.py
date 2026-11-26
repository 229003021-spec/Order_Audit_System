from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.models.sales import Invoice
from app.services.gst_service import get_business_settings


def generate_invoice_pdf(db: Session, invoice: Invoice) -> bytes:
    setting = get_business_settings(db)
    customer = invoice.customer

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"<b>TAX INVOICE</b> — {setting.company_name}", styles["Title"]))
    elements.append(
        Paragraph(
            f"{setting.address}<br/>GSTIN: <b>{setting.gstin}</b> | State: {setting.state} ({setting.state_code}) | Phone: {setting.phone}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 8))

    meta_data = [
        ["Invoice No:", invoice.invoice_number, "Invoice Date:", invoice.invoice_date.isoformat()],
        ["Financial Year:", invoice.financial_year, "Due Date:", invoice.due_date.isoformat()],
        ["Supply Type:", invoice.supply_type, "Place of Supply:", f"{invoice.place_of_supply_state} ({invoice.place_of_supply_code})"],
        ["Customer:", customer.name, "Customer GSTIN:", customer.gstin or "Unregistered"],
        ["Billing Address:", customer.billing_address, "Status:", invoice.status],
    ]
    meta_table = Table(meta_data, colWidths=[32 * mm, 60 * mm, 34 * mm, 54 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    item_rows = [
        ["#", "Item", "HSN", "Qty", "Rate", "Taxable", "CGST", "SGST", "IGST", "Total"]
    ]
    for idx, it in enumerate(invoice.items, start=1):
        item_rows.append(
            [
                str(idx),
                it.product_name,
                it.hsn_code,
                f"{it.quantity:.2f} {it.unit_code}",
                f"INR {it.unit_price:.2f}",
                f"INR {it.taxable_value:.2f}",
                f"INR {it.cgst_amount:.2f}",
                f"INR {it.sgst_amount:.2f}",
                f"INR {it.igst_amount:.2f}",
                f"INR {it.line_total:.2f}",
            ]
        )

    item_table = Table(
        item_rows,
        colWidths=[8 * mm, 38 * mm, 16 * mm, 22 * mm, 18 * mm, 20 * mm, 14 * mm, 14 * mm, 14 * mm, 20 * mm],
    )
    item_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(item_table)
    elements.append(Spacer(1, 10))

    outstanding = invoice.total_amount - invoice.paid_amount
    summary_rows = [
        ["Taxable Value", f"INR {invoice.taxable_value:.2f}"],
        ["CGST", f"INR {invoice.cgst_amount:.2f}"],
        ["SGST", f"INR {invoice.sgst_amount:.2f}"],
        ["IGST", f"INR {invoice.igst_amount:.2f}"],
        ["Grand Total", f"INR {invoice.total_amount:.2f}"],
        ["Paid Amount", f"INR {invoice.paid_amount:.2f}"],
        ["Outstanding Balance", f"INR {outstanding:.2f}"],
    ]
    summary_table = Table(summary_rows, colWidths=[50 * mm, 40 * mm], hAlign="RIGHT")
    summary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 4), (-1, 4), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("BACKGROUND", (0, 4), (-1, 4), colors.whitesmoke),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 14))
    elements.append(
        Paragraph(
            "<i>Note: Prototype tax invoice generated by FactoryFlow ERP for internal accounting and academic evaluation; not a certified GSTN e-invoice portal filing.</i>",
            styles["Normal"],
        )
    )

    doc.build(elements)
    return buffer.getvalue()


def generate_table_pdf(title: str, headers: list[str], rows: list[list[str]]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"<b>{title}</b>", styles["Heading2"]), Spacer(1, 6)]
    data = [headers] + rows
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buffer.getvalue()
