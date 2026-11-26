from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import DuplicateRequestError, NotFoundError, ValidationError
from app.models.inventory import StockBalance
from app.models.masters import BusinessSetting
from app.models.production import (
    BOM,
    ProductionExpense,
    ProductionMaterialIssue,
    ProductionOutput,
    ProductionRun,
)
from app.services.audit_service import log_audit
from app.services.inventory_service import record_stock_movement, resolve_item_meta
from app.services.unit_conversion import quantize_money, quantize_qty, to_base_unit


def _pct_variance(actual: Decimal, planned: Decimal) -> Decimal:
    if planned == Decimal("0"):
        return Decimal("0.00")
    return ((actual - planned) / planned * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _get_tolerance(db: Session) -> Decimal:
    setting = db.query(BusinessSetting).first()
    return Decimal(setting.variance_tolerance_pct) if setting else Decimal("3.00")


def recalculate_run_costing(db: Session, run: ProductionRun) -> ProductionRun:
    """Recalculate total production cost & cost per good unit using actual issues and allocated run expenses."""
    issues = (
        db.query(ProductionMaterialIssue)
        .filter(ProductionMaterialIssue.production_run_id == run.id)
        .all()
    )
    expenses = (
        db.query(ProductionExpense)
        .filter(ProductionExpense.production_run_id == run.id)
        .all()
    )

    raw_cost = Decimal("0.00")
    pkg_cost = Decimal("0.00")
    for issue in issues:
        if issue.item_category == "RAW_MATERIAL":
            raw_cost = quantize_money(raw_cost + Decimal(issue.total_cost))
        elif issue.item_category == "PACKAGING_MATERIAL":
            pkg_cost = quantize_money(pkg_cost + Decimal(issue.total_cost))

    labour_cost = Decimal("0.00")
    overhead_cost = Decimal("0.00")
    for exp in expenses:
        if exp.expense_type == "LABOUR":
            labour_cost = quantize_money(labour_cost + Decimal(exp.amount))
        else:
            overhead_cost = quantize_money(overhead_cost + Decimal(exp.amount))

    total_cost = quantize_money(raw_cost + pkg_cost + labour_cost + overhead_cost)
    good_qty = Decimal(run.actual_good_output_qty)
    cost_per_unit = (total_cost / good_qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if good_qty > Decimal("0") else Decimal("0.0000")

    run.raw_material_cost = raw_cost
    run.packaging_cost = pkg_cost
    run.labour_cost = labour_cost
    run.overhead_cost = overhead_cost
    run.total_production_cost = total_cost
    run.cost_per_good_unit = cost_per_unit
    db.flush()
    return run


def create_production_run(
    db: Session,
    *,
    product_id: int,
    bom_id: Optional[int],
    batch_multiplier: Decimal,
    production_date: date,
    actual_good_output_qty: Decimal,
    scrap_wastage_qty: Decimal,
    supervisor_id: Optional[int],
    notes: Optional[str],
    material_consumptions: list[dict],
    expenses: Optional[list[dict]] = None,
    idempotency_key: Optional[str] = None,
    user_id: Optional[int] = None,
    post_immediately: bool = True,
) -> ProductionRun:
    """
    Create and optionally post a production run.
    When post_immediately=True, executes atomically inside the caller's DB transaction:
    if any validation or stock check fails, the caller rolls back all changes.
    """
    if idempotency_key:
        existing_run = db.query(ProductionRun).filter(ProductionRun.idempotency_key == idempotency_key).first()
        if existing_run:
            raise DuplicateRequestError(f"Duplicate production request with idempotency key '{idempotency_key}' (Run {existing_run.run_number})")

    if bom_id:
        bom = db.query(BOM).filter(BOM.id == bom_id, BOM.product_id == product_id).first()
    else:
        bom = db.query(BOM).filter(BOM.product_id == product_id, BOM.is_active.is_(True)).first()
    if not bom:
        raise NotFoundError(f"Valid BOM not found for product id={product_id}")

    mult = Decimal(batch_multiplier)
    if mult <= Decimal("0"):
        raise ValidationError("Batch multiplier must be positive")

    planned_output = quantize_qty(Decimal(bom.expected_output_qty) * mult)
    good_output = quantize_qty(Decimal(actual_good_output_qty))
    scrap_qty = quantize_qty(Decimal(scrap_wastage_qty))
    if good_output < Decimal("0") or scrap_qty < Decimal("0"):
        raise ValidationError("Output and scrap quantities cannot be negative")

    count = db.query(func.count(ProductionRun.id)).scalar() or 0
    run_number = f"PRD-{production_date.strftime('%Y%m%d')}-{count + 1:04d}"

    run = ProductionRun(
        run_number=run_number,
        idempotency_key=idempotency_key,
        product_id=product_id,
        bom_id=bom.id,
        batch_multiplier=mult,
        planned_output_qty=planned_output,
        actual_good_output_qty=good_output,
        scrap_wastage_qty=scrap_qty,
        production_date=production_date,
        supervisor_id=supervisor_id or user_id,
        status="DRAFT",
        notes=notes,
        created_by=user_id,
    )
    db.add(run)
    db.flush()

    # Map provided consumptions by (item_category, item_id)
    provided_map = {(c["item_category"], int(c["item_id"])): c for c in material_consumptions}
    bom_keys = set()

    for bom_item in bom.items:
        key = (bom_item.item_category, bom_item.item_id)
        bom_keys.add(key)
        planned_qty = quantize_qty(Decimal(bom_item.standard_quantity) * mult)
        planned_qty_base = quantize_qty(Decimal(bom_item.standard_quantity_base) * mult)

        provided = provided_map.get(key)
        if provided:
            actual_qty = quantize_qty(Decimal(provided["actual_qty"]))
            damaged_qty = quantize_qty(Decimal(provided.get("damaged_qty", 0)))
            unit_code = provided.get("unit_code") or bom_item.unit_code
        else:
            actual_qty = planned_qty
            damaged_qty = Decimal("0.0000")
            unit_code = bom_item.unit_code

        actual_qty_base = to_base_unit(db, actual_qty, unit_code, bom_item.base_unit_code)
        damaged_qty_base = to_base_unit(db, damaged_qty, unit_code, bom_item.base_unit_code)

        db.add(
            ProductionMaterialIssue(
                production_run_id=run.id,
                item_category=bom_item.item_category,
                item_id=bom_item.item_id,
                planned_qty=planned_qty,
                actual_qty=actual_qty,
                damaged_qty=damaged_qty,
                unit_code=unit_code,
                planned_qty_base=planned_qty_base,
                actual_qty_base=actual_qty_base,
                damaged_qty_base=damaged_qty_base,
                base_unit_code=bom_item.base_unit_code,
            )
        )

    # Support extra unbudgeted material issues if provided
    for key, provided in provided_map.items():
        if key not in bom_keys:
            cat, item_id = key
            _, _, base_unit_code, _ = resolve_item_meta(db, cat, item_id)
            actual_qty = quantize_qty(Decimal(provided["actual_qty"]))
            damaged_qty = quantize_qty(Decimal(provided.get("damaged_qty", 0)))
            unit_code = provided.get("unit_code") or base_unit_code
            actual_qty_base = to_base_unit(db, actual_qty, unit_code, base_unit_code)
            damaged_qty_base = to_base_unit(db, damaged_qty, unit_code, base_unit_code)
            db.add(
                ProductionMaterialIssue(
                    production_run_id=run.id,
                    item_category=cat,
                    item_id=item_id,
                    planned_qty=Decimal("0.0000"),
                    actual_qty=actual_qty,
                    damaged_qty=damaged_qty,
                    unit_code=unit_code,
                    planned_qty_base=Decimal("0.0000"),
                    actual_qty_base=actual_qty_base,
                    damaged_qty_base=damaged_qty_base,
                    base_unit_code=base_unit_code,
                )
            )

    if expenses:
        for exp in expenses:
            db.add(
                ProductionExpense(
                    production_run_id=run.id,
                    expense_type=exp["expense_type"],
                    description=exp["description"],
                    amount=quantize_money(Decimal(exp["amount"])),
                    expense_date=exp.get("expense_date") or production_date,
                    created_by=user_id,
                )
            )

    db.flush()

    if post_immediately:
        post_production_run(db, run.id, user_id=user_id)

    return run


def post_production_run(db: Session, run_id: int, *, user_id: Optional[int]) -> ProductionRun:
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise NotFoundError(f"Production run id={run_id} not found")
    if run.status == "POSTED":
        raise DuplicateRequestError(f"Production run {run.run_number} is already posted; cannot double-deduct materials")
    if run.status == "REVERSED":
        raise ValidationError(f"Production run {run.run_number} is reversed and cannot be posted")

    tolerance = _get_tolerance(db)
    alert_messages: list[str] = []

    # 1-6. Validate & record raw material issues, packaging consumption, and damaged packaging
    for issue in run.material_issues:
        item_name, _, _, _ = resolve_item_meta(db, issue.item_category, issue.item_id)
        bal = (
            db.query(StockBalance)
            .filter(StockBalance.item_category == issue.item_category, StockBalance.item_id == issue.item_id)
            .first()
        )
        unit_cost_base = Decimal(bal.avg_unit_cost_base) if bal else Decimal("0.000000")

        total_issue_cost = Decimal("0.00")
        if Decimal(issue.actual_qty_base) > Decimal("0"):
            mov, _ = record_stock_movement(
                db,
                item_category=issue.item_category,
                item_id=issue.item_id,
                quantity_delta_base=-Decimal(issue.actual_qty_base),
                movement_type="PRODUCTION_ISSUE",
                source_document_type="PRODUCTION_RUN",
                source_document_id=run.id,
                transaction_date=run.production_date,
                created_by=user_id,
                unit_cost_base=unit_cost_base,
                reference_number=run.run_number,
                notes=f"Production issue for {run.run_number}",
            )
            total_issue_cost = quantize_money(total_issue_cost + Decimal(mov.total_cost))

        if Decimal(issue.damaged_qty_base) > Decimal("0"):
            dmg_mov, _ = record_stock_movement(
                db,
                item_category=issue.item_category,
                item_id=issue.item_id,
                quantity_delta_base=-Decimal(issue.damaged_qty_base),
                movement_type="PACKAGING_DAMAGE",
                source_document_type="PRODUCTION_RUN",
                source_document_id=run.id,
                transaction_date=run.production_date,
                created_by=user_id,
                unit_cost_base=unit_cost_base,
                reference_number=run.run_number,
                notes=f"Damaged packaging during {run.run_number}",
            )
            total_issue_cost = quantize_money(total_issue_cost + Decimal(dmg_mov.total_cost))

        # Variance on actual consumption vs planned consumption
        var_pct = _pct_variance(Decimal(issue.actual_qty_base), Decimal(issue.planned_qty_base))
        exceeds = abs(var_pct) > tolerance
        if exceeds:
            alert_messages.append(f"{item_name} consumption variance {var_pct:+}% (tolerance ±{tolerance}%)")

        issue.variance_pct = var_pct
        issue.exceeds_tolerance = exceeds
        issue.unit_cost_base = unit_cost_base
        issue.total_cost = total_issue_cost

    # 7. Calculate yield variance & record finished good output
    yield_var = _pct_variance(Decimal(run.actual_good_output_qty), Decimal(run.planned_output_qty))
    run.yield_variance_pct = yield_var
    if abs(yield_var) > tolerance:
        alert_messages.append(f"Yield variance {yield_var:+}% (tolerance ±{tolerance}%)")

    run.has_variance_alert = len(alert_messages) > 0
    run.variance_alert_summary = "; ".join(alert_messages) if alert_messages else None

    # 8-9. Calculate production cost before crediting finished goods valuation
    recalculate_run_costing(db, run)

    if Decimal(run.actual_good_output_qty) > Decimal("0"):
        db.add(
            ProductionOutput(
                production_run_id=run.id,
                product_id=run.product_id,
                good_qty=Decimal(run.actual_good_output_qty),
                damaged_qty=Decimal(run.scrap_wastage_qty),
                unit_code=run.bom.expected_output_unit_code,
                recorded_at=datetime.now(timezone.utc),
            )
        )
        record_stock_movement(
            db,
            item_category="FINISHED_GOOD",
            item_id=run.product_id,
            quantity_delta_base=Decimal(run.actual_good_output_qty),
            movement_type="PRODUCTION_OUTPUT",
            source_document_type="PRODUCTION_RUN",
            source_document_id=run.id,
            transaction_date=run.production_date,
            created_by=user_id,
            unit_cost_base=Decimal(run.cost_per_good_unit),
            reference_number=run.run_number,
            notes=f"Finished goods output from {run.run_number}",
        )

    run.status = "POSTED"
    run.posted_at = datetime.now(timezone.utc)
    run.posted_by = user_id
    db.flush()

    # 10. Audit log
    log_audit(
        db,
        user_id=user_id,
        action="PRODUCTION_POSTED",
        entity_type="ProductionRun",
        entity_id=run.id,
        new_values={
            "run_number": run.run_number,
            "actual_good_output_qty": str(run.actual_good_output_qty),
            "yield_variance_pct": str(run.yield_variance_pct),
            "total_production_cost": str(run.total_production_cost),
            "cost_per_good_unit": str(run.cost_per_good_unit),
            "alerts": run.variance_alert_summary,
        },
    )
    return run


def add_production_expense(
    db: Session,
    *,
    run_id: int,
    expense_type: str,
    description: str,
    amount: Decimal,
    expense_date: Optional[date],
    user_id: Optional[int],
) -> ProductionExpense:
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise NotFoundError(f"Production run id={run_id} not found")
    if run.status == "REVERSED":
        raise ValidationError("Cannot add expenses to a reversed production run")
    amt = quantize_money(Decimal(amount))
    if amt <= Decimal("0"):
        raise ValidationError("Expense amount must be positive")

    exp = ProductionExpense(
        production_run_id=run.id,
        expense_type=expense_type,
        description=description,
        amount=amt,
        expense_date=expense_date or run.production_date,
        created_by=user_id,
    )
    db.add(exp)
    db.flush()
    recalculate_run_costing(db, run)

    log_audit(
        db,
        user_id=user_id,
        action="PRODUCTION_EXPENSE_ADDED",
        entity_type="ProductionRun",
        entity_id=run.id,
        new_values={
            "expense_type": expense_type,
            "amount": str(amt),
            "new_total_cost": str(run.total_production_cost),
            "new_cost_per_good_unit": str(run.cost_per_good_unit),
        },
    )
    return exp


def reverse_production_run(db: Session, run_id: int, *, reason: str, user_id: Optional[int]) -> ProductionRun:
    """Create a documented reversal of a posted production run (posted runs are never edited directly)."""
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise NotFoundError(f"Production run id={run_id} not found")
    if run.status != "POSTED":
        raise ValidationError("Only POSTED production runs can be reversed")

    today = date.today()
    # Reverse finished goods output first (checks FG stock isn't already dispatched)
    if Decimal(run.actual_good_output_qty) > Decimal("0"):
        record_stock_movement(
            db,
            item_category="FINISHED_GOOD",
            item_id=run.product_id,
            quantity_delta_base=-Decimal(run.actual_good_output_qty),
            movement_type="STOCK_ADJUSTMENT",
            source_document_type="PRODUCTION_REVERSAL",
            source_document_id=run.id,
            transaction_date=today,
            created_by=user_id,
            unit_cost_base=Decimal(run.cost_per_good_unit),
            reference_number=f"REV-{run.run_number}",
            notes=f"Reversal of {run.run_number}: {reason}",
        )

    # Restore consumed materials
    for issue in run.material_issues:
        restore_qty = Decimal(issue.actual_qty_base) + Decimal(issue.damaged_qty_base)
        if restore_qty > Decimal("0"):
            record_stock_movement(
                db,
                item_category=issue.item_category,
                item_id=issue.item_id,
                quantity_delta_base=restore_qty,
                movement_type="STOCK_ADJUSTMENT",
                source_document_type="PRODUCTION_REVERSAL",
                source_document_id=run.id,
                transaction_date=today,
                created_by=user_id,
                unit_cost_base=Decimal(issue.unit_cost_base),
                reference_number=f"REV-{run.run_number}",
                notes=f"Material restore from reversal of {run.run_number}: {reason}",
            )

    run.status = "REVERSED"
    db.flush()
    log_audit(
        db,
        user_id=user_id,
        action="PRODUCTION_REVERSED",
        entity_type="ProductionRun",
        entity_id=run.id,
        previous_values={"status": "POSTED"},
        new_values={"status": "REVERSED", "reason": reason},
    )
    return run
