from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import InsufficientStockError, NotFoundError, ValidationError
from app.models.inventory import StockAdjustment, StockBalance, StockBatch, StockMovement
from app.models.masters import PackagingMaterial, Product, RawMaterial, Unit
from app.services.audit_service import log_audit
from app.services.unit_conversion import quantize_money, quantize_qty, quantize_rate

RECEIPT_MOVEMENTS = {"OPENING_STOCK", "PURCHASE_RECEIPT", "PRODUCTION_OUTPUT", "SALES_RETURN"}
ISSUE_MOVEMENTS = {"PRODUCTION_ISSUE", "SALES_DISPATCH", "PURCHASE_RETURN", "PACKAGING_DAMAGE"}


def resolve_item_meta(db: Session, item_category: str, item_id: int) -> tuple[str, str, str, Decimal]:
    """Return (item_name, sku, base_unit_code, reorder_level_base)."""
    if item_category == "RAW_MATERIAL":
        item = db.query(RawMaterial).filter(RawMaterial.id == item_id).first()
        if not item:
            raise NotFoundError(f"Raw material id={item_id} not found")
        unit = db.query(Unit).filter(Unit.id == item.base_unit_id).first()
        return item.name, item.sku, unit.code if unit else "g", Decimal(item.reorder_level_base)
    if item_category == "PACKAGING_MATERIAL":
        item = db.query(PackagingMaterial).filter(PackagingMaterial.id == item_id).first()
        if not item:
            raise NotFoundError(f"Packaging material id={item_id} not found")
        unit = db.query(Unit).filter(Unit.id == item.base_unit_id).first()
        return item.name, item.sku, unit.code if unit else "piece", Decimal(item.reorder_level_base)
    if item_category == "FINISHED_GOOD":
        item = db.query(Product).filter(Product.id == item_id).first()
        if not item:
            raise NotFoundError(f"Product id={item_id} not found")
        unit = db.query(Unit).filter(Unit.id == item.unit_id).first()
        return item.name, item.sku, unit.code if unit else "packet", Decimal(item.reorder_level)
    raise ValidationError(f"Invalid item_category '{item_category}'")


def _get_or_create_balance_locked(
    db: Session,
    item_category: str,
    item_id: int,
    base_unit_code: str,
) -> StockBalance:
    query = db.query(StockBalance).filter(
        StockBalance.item_category == item_category,
        StockBalance.item_id == item_id,
    )
    if db.bind and db.bind.dialect.name != "sqlite":
        query = query.with_for_update()

    balance = query.first()
    if balance is None:
        balance = StockBalance(
            item_category=item_category,
            item_id=item_id,
            base_unit_code=base_unit_code,
            quantity_on_hand=Decimal("0.0000"),
            avg_unit_cost_base=Decimal("0.000000"),
            total_inventory_value=Decimal("0.00"),
        )
        db.add(balance)
        db.flush()
    return balance


def get_current_stock_base(db: Session, item_category: str, item_id: int) -> Decimal:
    bal = (
        db.query(StockBalance)
        .filter(StockBalance.item_category == item_category, StockBalance.item_id == item_id)
        .first()
    )
    return Decimal(bal.quantity_on_hand) if bal else Decimal("0.0000")


def get_ledger_sum_base(db: Session, item_category: str, item_id: int) -> Decimal:
    total = (
        db.query(func.coalesce(func.sum(StockMovement.quantity_delta), 0))
        .filter(StockMovement.item_category == item_category, StockMovement.item_id == item_id)
        .scalar()
    )
    return quantize_qty(Decimal(total or 0))


def _update_batches_fefo(
    db: Session,
    *,
    item_category: str,
    item_id: int,
    base_unit_code: str,
    delta: Decimal,
    applied_cost: Decimal,
    transaction_date: date,
    batch_number: Optional[str],
    expiry_date: Optional[date],
) -> Optional[str]:
    """Maintain batch ledger and perform FEFO deduction when batches exist."""
    if delta > Decimal("0"):
        eff_batch = batch_number or f"BATCH-{transaction_date.strftime('%Y%m%d')}-{item_category[:2]}{item_id}"
        batch = (
            db.query(StockBatch)
            .filter(
                StockBatch.item_category == item_category,
                StockBatch.item_id == item_id,
                StockBatch.batch_number == eff_batch,
            )
            .first()
        )
        if batch is None:
            batch = StockBatch(
                item_category=item_category,
                item_id=item_id,
                batch_number=eff_batch,
                manufactured_date=transaction_date,
                expiry_date=expiry_date,
                base_unit_code=base_unit_code,
                quantity_received=delta,
                quantity_remaining=delta,
                unit_cost_base=applied_cost,
            )
            db.add(batch)
        else:
            batch.quantity_received = quantize_qty(Decimal(batch.quantity_received) + delta)
            batch.quantity_remaining = quantize_qty(Decimal(batch.quantity_remaining) + delta)
            if expiry_date and not batch.expiry_date:
                batch.expiry_date = expiry_date
        db.flush()
        return eff_batch

    # Deduction: FEFO order (earliest expiry first, then oldest batch)
    to_deduct = abs(delta)
    if batch_number:
        batches = (
            db.query(StockBatch)
            .filter(
                StockBatch.item_category == item_category,
                StockBatch.item_id == item_id,
                StockBatch.batch_number == batch_number,
                StockBatch.quantity_remaining > 0,
            )
            .all()
        )
    else:
        batches = (
            db.query(StockBatch)
            .filter(
                StockBatch.item_category == item_category,
                StockBatch.item_id == item_id,
                StockBatch.quantity_remaining > 0,
            )
            .order_by(StockBatch.expiry_date.asc().nullslast(), StockBatch.id.asc())
            .all()
        )

    used_batches: list[str] = []
    for b in batches:
        if to_deduct <= Decimal("0"):
            break
        avail = Decimal(b.quantity_remaining)
        take = min(avail, to_deduct)
        b.quantity_remaining = quantize_qty(avail - take)
        to_deduct = quantize_qty(to_deduct - take)
        used_batches.append(b.batch_number)

    db.flush()
    return used_batches[0] if len(used_batches) == 1 else (",".join(used_batches) if used_batches else batch_number)


def record_stock_movement(
    db: Session,
    *,
    item_category: str,
    item_id: int,
    quantity_delta_base: Decimal,
    movement_type: str,
    source_document_type: str,
    source_document_id: int,
    transaction_date: date,
    created_by: Optional[int],
    unit_cost_base: Optional[Decimal] = None,
    reference_number: Optional[str] = None,
    batch_number: Optional[str] = None,
    expiry_date: Optional[date] = None,
    notes: Optional[str] = None,
) -> tuple[StockMovement, StockBalance]:
    """
    Append an immutable stock movement to the ledger and update StockBalance + StockBatch atomically.
    Enforces non-negative stock and weighted-average valuation on receipts.
    """
    item_name, _, base_unit_code, _ = resolve_item_meta(db, item_category, item_id)
    delta = quantize_qty(Decimal(quantity_delta_base))
    if delta == Decimal("0"):
        raise ValidationError("Stock movement quantity cannot be zero")

    balance = _get_or_create_balance_locked(db, item_category, item_id, base_unit_code)
    current_qty = Decimal(balance.quantity_on_hand)
    current_avg = Decimal(balance.avg_unit_cost_base)
    current_value = Decimal(balance.total_inventory_value)

    new_qty = quantize_qty(current_qty + delta)
    if new_qty < Decimal("0"):
        raise InsufficientStockError(
            f"Insufficient stock for {item_name} ({item_category}): available {current_qty} {base_unit_code}, "
            f"requested issue {abs(delta)} {base_unit_code}."
        )

    if delta > Decimal("0"):
        applied_cost = quantize_rate(Decimal(unit_cost_base)) if unit_cost_base is not None else current_avg
        movement_value = quantize_money(delta * applied_cost)
        if movement_type in RECEIPT_MOVEMENTS or (movement_type == "STOCK_ADJUSTMENT" and unit_cost_base is not None):
            new_total_value = quantize_money(current_value + movement_value)
            new_avg = quantize_rate(new_total_value / new_qty) if new_qty > Decimal("0") else Decimal("0.000000")
        else:
            new_avg = current_avg
            new_total_value = quantize_money(new_qty * new_avg)
    else:
        applied_cost = quantize_rate(Decimal(unit_cost_base)) if unit_cost_base is not None else current_avg
        movement_value = quantize_money(abs(delta) * applied_cost)
        new_avg = current_avg if new_qty > Decimal("0") else Decimal("0.000000")
        new_total_value = quantize_money(new_qty * new_avg)

    resolved_batch = _update_batches_fefo(
        db,
        item_category=item_category,
        item_id=item_id,
        base_unit_code=base_unit_code,
        delta=delta,
        applied_cost=applied_cost,
        transaction_date=transaction_date,
        batch_number=batch_number,
        expiry_date=expiry_date,
    )

    movement = StockMovement(
        item_id=item_id,
        item_category=item_category,
        quantity_delta=delta,
        quantity_abs=abs(delta),
        base_unit_code=base_unit_code,
        unit_cost_base=applied_cost,
        total_cost=movement_value,
        movement_type=movement_type,
        source_document_type=source_document_type,
        source_document_id=source_document_id,
        reference_number=reference_number,
        batch_number=resolved_batch,
        expiry_date=expiry_date,
        notes=notes,
        transaction_date=transaction_date,
        created_by=created_by,
    )
    db.add(movement)

    balance.quantity_on_hand = new_qty
    balance.avg_unit_cost_base = new_avg
    balance.total_inventory_value = new_total_value
    db.flush()

    return movement, balance


def create_stock_adjustment(
    db: Session,
    *,
    item_category: str,
    item_id: int,
    quantity_delta_base: Decimal,
    reason: str,
    adjustment_date: date,
    user_id: Optional[int],
    unit_cost_base: Optional[Decimal] = None,
    require_approval: bool = False,
) -> StockAdjustment:
    _, _, base_unit_code, _ = resolve_item_meta(db, item_category, item_id)
    count = db.query(func.count(StockAdjustment.id)).scalar() or 0
    adj_number = f"ADJ-{adjustment_date.strftime('%Y%m%d')}-{count + 1:04d}"

    bal = (
        db.query(StockBalance)
        .filter(StockBalance.item_category == item_category, StockBalance.item_id == item_id)
        .first()
    )
    effective_cost = unit_cost_base if unit_cost_base is not None else (Decimal(bal.avg_unit_cost_base) if bal else Decimal("0"))

    adj = StockAdjustment(
        adjustment_number=adj_number,
        item_category=item_category,
        item_id=item_id,
        quantity_delta_base=quantize_qty(Decimal(quantity_delta_base)),
        base_unit_code=base_unit_code,
        unit_cost_base=quantize_rate(Decimal(effective_cost)),
        reason=reason,
        adjustment_date=adjustment_date,
        status="PENDING" if require_approval else "APPROVED",
        approved_by=None if require_approval else user_id,
        approved_at=None if require_approval else datetime.now(timezone.utc),
        created_by=user_id,
    )
    db.add(adj)
    db.flush()

    if not require_approval:
        record_stock_movement(
            db,
            item_category=item_category,
            item_id=item_id,
            quantity_delta_base=quantity_delta_base,
            movement_type="STOCK_ADJUSTMENT",
            source_document_type="STOCK_ADJUSTMENT",
            source_document_id=adj.id,
            transaction_date=adjustment_date,
            created_by=user_id,
            unit_cost_base=effective_cost,
            reference_number=adj_number,
            notes=reason,
        )

    log_audit(
        db,
        user_id=user_id,
        action="STOCK_ADJUSTMENT_REQUESTED" if require_approval else "STOCK_ADJUSTMENT",
        entity_type="StockAdjustment",
        entity_id=adj.id,
        new_values={
            "adjustment_number": adj_number,
            "item_category": item_category,
            "item_id": item_id,
            "quantity_delta_base": str(quantity_delta_base),
            "status": adj.status,
            "reason": reason,
        },
    )
    return adj


def approve_stock_adjustment(db: Session, adjustment_id: int, *, user_id: Optional[int]) -> StockAdjustment:
    adj = db.query(StockAdjustment).filter(StockAdjustment.id == adjustment_id).first()
    if not adj:
        raise NotFoundError(f"Stock adjustment id={adjustment_id} not found")
    if adj.status != "PENDING":
        raise ValidationError(f"Only PENDING adjustments can be approved (current: {adj.status})")

    record_stock_movement(
        db,
        item_category=adj.item_category,
        item_id=adj.item_id,
        quantity_delta_base=Decimal(adj.quantity_delta_base),
        movement_type="STOCK_ADJUSTMENT",
        source_document_type="STOCK_ADJUSTMENT",
        source_document_id=adj.id,
        transaction_date=adj.adjustment_date,
        created_by=user_id,
        unit_cost_base=Decimal(adj.unit_cost_base),
        reference_number=adj.adjustment_number,
        notes=f"Approved adjustment: {adj.reason}",
    )
    adj.status = "APPROVED"
    adj.approved_by = user_id
    adj.approved_at = datetime.now(timezone.utc)
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="STOCK_ADJUSTMENT_APPROVED",
        entity_type="StockAdjustment",
        entity_id=adj.id,
        previous_values={"status": "PENDING"},
        new_values={"status": "APPROVED"},
    )
    return adj


def reject_stock_adjustment(db: Session, adjustment_id: int, *, reason: str, user_id: Optional[int]) -> StockAdjustment:
    adj = db.query(StockAdjustment).filter(StockAdjustment.id == adjustment_id).first()
    if not adj:
        raise NotFoundError(f"Stock adjustment id={adjustment_id} not found")
    if adj.status != "PENDING":
        raise ValidationError(f"Only PENDING adjustments can be rejected (current: {adj.status})")
    adj.status = "REJECTED"
    adj.rejection_reason = reason
    adj.approved_by = user_id
    adj.approved_at = datetime.now(timezone.utc)
    db.flush()
    log_audit(
        db,
        user_id=user_id,
        action="STOCK_ADJUSTMENT_REJECTED",
        entity_type="StockAdjustment",
        entity_id=adj.id,
        previous_values={"status": "PENDING"},
        new_values={"status": "REJECTED", "reason": reason},
    )
    return adj


def get_stock_summary(db: Session, item_category: Optional[str] = None) -> list[dict]:
    categories = [item_category] if item_category else ["RAW_MATERIAL", "PACKAGING_MATERIAL", "FINISHED_GOOD"]
    results = []
    for cat in categories:
        if cat == "RAW_MATERIAL":
            items = db.query(RawMaterial).filter(RawMaterial.is_active.is_(True)).all()
        elif cat == "PACKAGING_MATERIAL":
            items = db.query(PackagingMaterial).filter(PackagingMaterial.is_active.is_(True)).all()
        elif cat == "FINISHED_GOOD":
            items = db.query(Product).filter(Product.is_active.is_(True)).all()
        else:
            continue

        for item in items:
            name, sku, base_unit_code, reorder_level = resolve_item_meta(db, cat, item.id)
            bal = (
                db.query(StockBalance)
                .filter(StockBalance.item_category == cat, StockBalance.item_id == item.id)
                .first()
            )
            qty_base = Decimal(bal.quantity_on_hand) if bal else Decimal("0.0000")
            avg_cost_base = Decimal(bal.avg_unit_cost_base) if bal else Decimal("0.000000")
            total_val = Decimal(bal.total_inventory_value) if bal else Decimal("0.00")
            ledger_qty = get_ledger_sum_base(db, cat, item.id)

            display_unit = base_unit_code
            display_qty = qty_base
            display_avg_cost = avg_cost_base
            if cat == "RAW_MATERIAL" and getattr(item, "display_unit_code", None):
                display_unit = item.display_unit_code
                unit_row = db.query(Unit).filter(Unit.code == display_unit).first()
                if unit_row and Decimal(unit_row.conversion_to_base) > 0:
                    factor = Decimal(unit_row.conversion_to_base)
                    display_qty = quantize_qty(qty_base / factor)
                    display_avg_cost = quantize_rate(avg_cost_base * factor)

            results.append(
                {
                    "item_category": cat,
                    "item_id": item.id,
                    "item_name": name,
                    "sku": sku,
                    "base_unit_code": base_unit_code,
                    "quantity_on_hand_base": qty_base,
                    "ledger_reconciled_qty_base": ledger_qty,
                    "is_reconciled": qty_base == ledger_qty,
                    "display_unit_code": display_unit,
                    "display_quantity": display_qty,
                    "avg_unit_cost_base": avg_cost_base,
                    "display_avg_unit_cost": display_avg_cost,
                    "total_inventory_value": total_val,
                    "reorder_level_base": reorder_level,
                    "is_low_stock": qty_base <= reorder_level,
                }
            )
    return results
