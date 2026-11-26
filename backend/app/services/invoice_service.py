from datetime import date, timedelta
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.finance import CreditNote
from app.models.sales import Invoice, InvoiceItem, Order
from app.services.audit_service import log_audit
from app.services.gst_service import compute_gst_breakdown, get_business_settings
from app.services.unit_conversion import quantize_money


def _next_invoice_sequence(db: Session, financial_year: str) -> int:
    max_seq = (
        db.query(func.coalesce(func.max(Invoice.sequence_number), 0))
        .filter(Invoice.financial_year == financial_year)
        .scalar()
    )
    return int(max_seq or 0) + 1


def create_invoice_from_order(
    db: Session,
    *,
    order_id: int,
    invoice_date: date,
    user_id: Optional[int],
) -> Invoice:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if order.status != "APPROVED":
        raise ValidationError(f"Order {order.order_number} must be APPROVED before invoicing (current: {order.status})")

    existing = db.query(Invoice).filter(Invoice.order_id == order.id, Invoice.status == "POSTED").first()
    if existing:
        raise ValidationError(f"Order {order.order_number} already has posted invoice {existing.invoice_number}")

    setting = get_business_settings(db)
    fy = setting.current_financial_year
    seq = _next_invoice_sequence(db, fy)
    invoice_number = f"{setting.invoice_prefix}/{fy}/{seq:04d}"

    customer = order.customer
    due_date = invoice_date + timedelta(days=customer.credit_terms_days)

    total_taxable = Decimal("0.00")
    total_cgst = Decimal("0.00")
    total_sgst = Decimal("0.00")
    total_igst = Decimal("0.00")
    supply_type = "INTRA_STATE"

    invoice_items: list[InvoiceItem] = []
    for o_item in order.items:
        product = o_item.product
        taxable = quantize_money(Decimal(o_item.quantity) * Decimal(o_item.unit_price))
        gst = compute_gst_breakdown(
            taxable_value=taxable,
            gst_rate=Decimal(product.gst_rate),
            supplier_state=setting.state,
            supplier_state_code=setting.state_code,
            customer_state=customer.state,
            customer_state_code=customer.state_code,
        )
        supply_type = gst["supply_type"]
        total_taxable = quantize_money(total_taxable + taxable)
        total_cgst = quantize_money(total_cgst + gst["cgst_amount"])
        total_sgst = quantize_money(total_sgst + gst["sgst_amount"])
        total_igst = quantize_money(total_igst + gst["igst_amount"])

        invoice_items.append(
            InvoiceItem(
                product_id=product.id,
                product_name=product.name,
                hsn_code=product.hsn_code,
                quantity=o_item.quantity,
                dispatched_quantity=Decimal("0.0000"),
                unit_code=o_item.unit_code,
                unit_price=o_item.unit_price,
                taxable_value=taxable,
                gst_rate=product.gst_rate,
                cgst_rate=gst["cgst_rate"],
                sgst_rate=gst["sgst_rate"],
                igst_rate=gst["igst_rate"],
                cgst_amount=gst["cgst_amount"],
                sgst_amount=gst["sgst_amount"],
                igst_amount=gst["igst_amount"],
                line_total=gst["line_total"],
            )
        )

    total_amount = quantize_money(total_taxable + total_cgst + total_sgst + total_igst)

    invoice = Invoice(
        invoice_number=invoice_number,
        financial_year=fy,
        sequence_number=seq,
        order_id=order.id,
        customer_id=customer.id,
        invoice_date=invoice_date,
        due_date=due_date,
        supply_type=supply_type,
        place_of_supply_state=customer.state,
        place_of_supply_code=customer.state_code,
        taxable_value=total_taxable,
        cgst_amount=total_cgst,
        sgst_amount=total_sgst,
        igst_amount=total_igst,
        total_amount=total_amount,
        paid_amount=Decimal("0.00"),
        status="POSTED",
        fulfilment_status="PENDING",
        created_by=user_id,
    )
    invoice.items = invoice_items
    db.add(invoice)

    order.status = "INVOICED"
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="INVOICE_CREATED",
        entity_type="Invoice",
        entity_id=invoice.id,
        new_values={
            "invoice_number": invoice.invoice_number,
            "order_number": order.order_number,
            "supply_type": supply_type,
            "taxable_value": str(total_taxable),
            "cgst_amount": str(total_cgst),
            "sgst_amount": str(total_sgst),
            "igst_amount": str(total_igst),
            "total_amount": str(total_amount),
        },
    )
    return invoice


def cancel_invoice_with_credit_note(
    db: Session,
    *,
    invoice_id: int,
    reason: str,
    credit_date: date,
    user_id: Optional[int],
) -> CreditNote:
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise NotFoundError(f"Invoice id={invoice_id} not found")
    if invoice.status == "CANCELLED":
        raise ValidationError("Invoice is already cancelled")
    if invoice.fulfilment_status != "PENDING":
        raise ValidationError("Cannot cancel an invoice that has already been dispatched; issue a sales return credit note instead")

    count = db.query(func.count(CreditNote.id)).scalar() or 0
    cn_number = f"CN-{invoice.financial_year}-{count + 1:04d}"

    cn = CreditNote(
        credit_note_number=cn_number,
        invoice_id=invoice.id,
        customer_id=invoice.customer_id,
        credit_date=credit_date,
        taxable_value=invoice.taxable_value,
        cgst_amount=invoice.cgst_amount,
        sgst_amount=invoice.sgst_amount,
        igst_amount=invoice.igst_amount,
        total_amount=invoice.total_amount,
        reason=reason,
        created_by=user_id,
    )
    db.add(cn)

    invoice.status = "CANCELLED"
    invoice.cancellation_reason = reason
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="INVOICE_CANCELLED_CREDIT_NOTE",
        entity_type="Invoice",
        entity_id=invoice.id,
        previous_values={"status": "POSTED"},
        new_values={"status": "CANCELLED", "credit_note_number": cn_number, "reason": reason},
    )
    return cn
