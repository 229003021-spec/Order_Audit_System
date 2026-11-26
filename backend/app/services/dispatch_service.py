from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.sales import Dispatch, DispatchItem, Invoice
from app.services.audit_service import log_audit
from app.services.inventory_service import record_stock_movement
from app.services.unit_conversion import quantize_qty


def create_dispatch(
    db: Session,
    *,
    invoice_id: int,
    dispatch_date: date,
    reference_number: Optional[str],
    notes: Optional[str],
    items: Optional[list[dict]],
    user_id: Optional[int],
) -> Dispatch:
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise NotFoundError(f"Invoice id={invoice_id} not found")
    if invoice.status != "POSTED":
        raise ValidationError(f"Cannot dispatch against invoice {invoice.invoice_number} with status '{invoice.status}'")

    count = db.query(func.count(Dispatch.id)).scalar() or 0
    dispatch_number = f"DSP-{dispatch_date.strftime('%Y%m%d')}-{count + 1:04d}"

    # Default to dispatching all remaining quantities on the invoice if items list omitted
    inv_item_map = {it.id: it for it in invoice.items}
    inv_by_product = {it.product_id: it for it in invoice.items}

    if not items:
        dispatch_lines = []
        for it in invoice.items:
            remaining = quantize_qty(Decimal(it.quantity) - Decimal(it.dispatched_quantity))
            if remaining > Decimal("0"):
                dispatch_lines.append({"invoice_item_id": it.id, "product_id": it.product_id, "quantity": remaining})
    else:
        dispatch_lines = items

    if not dispatch_lines:
        raise ValidationError("No remaining items left to dispatch on this invoice")

    dispatch = Dispatch(
        dispatch_number=dispatch_number,
        invoice_id=invoice.id,
        dispatch_date=dispatch_date,
        reference_number=reference_number,
        status="DISPATCHED",
        notes=notes,
        posted_at=datetime.now(timezone.utc),
        created_by=user_id,
    )
    db.add(dispatch)
    db.flush()

    for line in dispatch_lines:
        inv_item = inv_item_map.get(line.get("invoice_item_id")) if line.get("invoice_item_id") else inv_by_product.get(line["product_id"])
        if not inv_item:
            raise ValidationError(f"Product id={line.get('product_id')} is not on invoice {invoice.invoice_number}")

        qty = quantize_qty(Decimal(line["quantity"]))
        if qty <= Decimal("0"):
            raise ValidationError("Dispatch quantity must be positive")

        remaining = quantize_qty(Decimal(inv_item.quantity) - Decimal(inv_item.dispatched_quantity))
        if qty > remaining:
            raise ValidationError(
                f"Dispatch quantity {qty} exceeds remaining invoice quantity {remaining} for {inv_item.product_name}"
            )

        record_stock_movement(
            db,
            item_category="FINISHED_GOOD",
            item_id=inv_item.product_id,
            quantity_delta_base=-qty,
            movement_type="SALES_DISPATCH",
            source_document_type="DISPATCH",
            source_document_id=dispatch.id,
            transaction_date=dispatch_date,
            created_by=user_id,
            reference_number=dispatch_number,
            notes=f"Dispatch against {invoice.invoice_number}",
        )

        inv_item.dispatched_quantity = quantize_qty(Decimal(inv_item.dispatched_quantity) + qty)
        db.add(
            DispatchItem(
                dispatch_id=dispatch.id,
                invoice_item_id=inv_item.id,
                product_id=inv_item.product_id,
                quantity=qty,
                unit_code=inv_item.unit_code,
            )
        )

    db.flush()
    all_done = all(Decimal(it.dispatched_quantity) >= Decimal(it.quantity) for it in invoice.items)
    invoice.fulfilment_status = "DISPATCHED" if all_done else "PARTIALLY_DISPATCHED"
    if invoice.order:
        invoice.order.status = "DISPATCHED" if all_done else "PARTIALLY_DISPATCHED"
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="DISPATCH_POSTED",
        entity_type="Dispatch",
        entity_id=dispatch.id,
        new_values={
            "dispatch_number": dispatch_number,
            "invoice_number": invoice.invoice_number,
            "fulfilment_status": invoice.fulfilment_status,
        },
    )
    return dispatch
