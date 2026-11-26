from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.masters import Supplier
from app.models.purchases import Purchase, PurchaseItem
from app.services.audit_service import log_audit
from app.services.inventory_service import record_stock_movement, resolve_item_meta
from app.services.unit_conversion import convert_rate_to_base, quantize_money, to_base_unit


def create_purchase(
    db: Session,
    *,
    supplier_id: int,
    purchase_date: date,
    reference_number: Optional[str],
    notes: Optional[str],
    items: list[dict],
    user_id: Optional[int],
    post_immediately: bool = False,
) -> Purchase:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id, Supplier.is_active.is_(True)).first()
    if not supplier:
        raise NotFoundError(f"Supplier id={supplier_id} not found")
    if not items:
        raise ValidationError("Purchase must contain at least one item")

    count = db.query(func.count(Purchase.id)).scalar() or 0
    purchase_number = f"PO-{purchase_date.strftime('%Y%m%d')}-{count + 1:04d}"

    purchase = Purchase(
        purchase_number=purchase_number,
        supplier_id=supplier_id,
        reference_number=reference_number,
        purchase_date=purchase_date,
        status="DRAFT",
        notes=notes,
        created_by=user_id,
    )
    db.add(purchase)
    db.flush()

    total_amount = Decimal("0.00")
    for line in items:
        cat = line["item_category"]
        if cat not in ("RAW_MATERIAL", "PACKAGING_MATERIAL"):
            raise ValidationError(f"Purchases only support RAW_MATERIAL or PACKAGING_MATERIAL, got '{cat}'")
        item_id = line["item_id"]
        _, _, base_unit_code, _ = resolve_item_meta(db, cat, item_id)

        qty = Decimal(line["quantity"])
        unit_code = line["unit_code"]
        unit_rate = Decimal(line["unit_rate"])
        if qty <= Decimal("0") or unit_rate < Decimal("0"):
            raise ValidationError("Purchase quantity must be positive and rate non-negative")

        qty_base = to_base_unit(db, qty, unit_code, base_unit_code)
        rate_base = convert_rate_to_base(db, unit_rate, unit_code, base_unit_code)
        line_total = quantize_money(qty * unit_rate)
        total_amount = quantize_money(total_amount + line_total)

        p_item = PurchaseItem(
            purchase_id=purchase.id,
            item_category=cat,
            item_id=item_id,
            quantity=qty,
            unit_code=unit_code,
            quantity_base=qty_base,
            base_unit_code=base_unit_code,
            unit_rate=unit_rate,
            unit_rate_base=rate_base,
            line_total=line_total,
        )
        db.add(p_item)

    purchase.total_amount = total_amount
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="PURCHASE_CREATED",
        entity_type="Purchase",
        entity_id=purchase.id,
        new_values={
            "purchase_number": purchase.purchase_number,
            "supplier_id": supplier_id,
            "total_amount": str(total_amount),
        },
    )

    if post_immediately:
        post_purchase(db, purchase.id, user_id=user_id)

    return purchase


def post_purchase(db: Session, purchase_id: int, *, user_id: Optional[int]) -> Purchase:
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise NotFoundError(f"Purchase id={purchase_id} not found")
    if purchase.status == "POSTED":
        raise ValidationError(f"Purchase {purchase.purchase_number} is already posted")

    for item in purchase.items:
        record_stock_movement(
            db,
            item_category=item.item_category,
            item_id=item.item_id,
            quantity_delta_base=Decimal(item.quantity_base),
            movement_type="PURCHASE_RECEIPT",
            source_document_type="PURCHASE",
            source_document_id=purchase.id,
            transaction_date=purchase.purchase_date,
            created_by=user_id,
            unit_cost_base=Decimal(item.unit_rate_base),
            reference_number=purchase.purchase_number,
            notes=f"Purchase receipt from supplier #{purchase.supplier_id}",
        )

    purchase.status = "POSTED"
    purchase.posted_at = datetime.now(timezone.utc)
    purchase.posted_by = user_id
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="PURCHASE_POSTED",
        entity_type="Purchase",
        entity_id=purchase.id,
        previous_values={"status": "DRAFT"},
        new_values={"status": "POSTED", "total_amount": str(purchase.total_amount)},
    )
    return purchase
