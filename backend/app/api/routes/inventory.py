from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.auth import User
from app.models.inventory import StockAdjustment, StockBatch, StockMovement
from app.schemas.all import StockAdjustmentCreate, StockAdjustmentRejectRequest
from app.services.inventory_service import (
    approve_stock_adjustment,
    create_stock_adjustment,
    get_current_stock_base,
    get_ledger_sum_base,
    get_stock_summary,
    reject_stock_adjustment,
    resolve_item_meta,
)

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("/summary")
def inventory_summary(
    item_category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = get_stock_summary(db, item_category)
    return [
        {k: (str(v) if not isinstance(v, (bool, int, str)) else v) for k, v in r.items()}
        for r in rows
    ]


@router.get("/item/{item_category}/{item_id}")
def item_stock(
    item_category: str,
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    name, sku, base_unit_code, reorder = resolve_item_meta(db, item_category, item_id)
    qty = get_current_stock_base(db, item_category, item_id)
    ledger_qty = get_ledger_sum_base(db, item_category, item_id)
    return {
        "item_category": item_category,
        "item_id": item_id,
        "item_name": name,
        "sku": sku,
        "base_unit_code": base_unit_code,
        "quantity_on_hand_base": str(qty),
        "ledger_reconciled_qty_base": str(ledger_qty),
        "is_reconciled": qty == ledger_qty,
        "reorder_level_base": str(reorder),
    }


@router.get("/ledger")
def stock_ledger(
    item_category: Optional[str] = None,
    item_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(StockMovement)
    if item_category:
        q = q.filter(StockMovement.item_category == item_category)
    if item_id is not None:
        q = q.filter(StockMovement.item_id == item_id)
    if start_date:
        q = q.filter(StockMovement.transaction_date >= start_date)
    if end_date:
        q = q.filter(StockMovement.transaction_date <= end_date)
    movements = q.order_by(StockMovement.transaction_date.desc(), StockMovement.id.desc()).all()
    results = []
    for m in movements:
        name, _, _, _ = resolve_item_meta(db, m.item_category, m.item_id)
        results.append(
            {
                "id": m.id,
                "item_category": m.item_category,
                "item_id": m.item_id,
                "item_name": name,
                "quantity_delta": str(m.quantity_delta),
                "quantity_abs": str(m.quantity_abs),
                "base_unit_code": m.base_unit_code,
                "unit_cost_base": str(m.unit_cost_base),
                "total_cost": str(m.total_cost),
                "movement_type": m.movement_type,
                "source_document_type": m.source_document_type,
                "source_document_id": m.source_document_id,
                "reference_number": m.reference_number,
                "batch_number": m.batch_number,
                "expiry_date": m.expiry_date.isoformat() if m.expiry_date else None,
                "notes": m.notes,
                "transaction_date": m.transaction_date.isoformat(),
                "created_at": m.created_at.isoformat(),
            }
        )
    return results


@router.get("/batches")
def list_batches(
    item_category: Optional[str] = None,
    item_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(StockBatch).filter(StockBatch.quantity_remaining > 0)
    if item_category:
        q = q.filter(StockBatch.item_category == item_category)
    if item_id is not None:
        q = q.filter(StockBatch.item_id == item_id)
    batches = q.order_by(StockBatch.expiry_date.asc().nullslast(), StockBatch.id.asc()).all()
    res = []
    for b in batches:
        name, _, _, _ = resolve_item_meta(db, b.item_category, b.item_id)
        res.append(
            {
                "id": b.id,
                "item_category": b.item_category,
                "item_id": b.item_id,
                "item_name": name,
                "batch_number": b.batch_number,
                "manufactured_date": b.manufactured_date.isoformat() if b.manufactured_date else None,
                "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
                "quantity_received": str(b.quantity_received),
                "quantity_remaining": str(b.quantity_remaining),
                "base_unit_code": b.base_unit_code,
            }
        )
    return res


@router.get("/alerts")
def low_stock_alerts(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = get_stock_summary(db)
    return [
        {k: (str(v) if not isinstance(v, (bool, int, str)) else v) for k, v in r.items()}
        for r in rows
        if r["is_low_stock"]
    ]


@router.get("/adjustments")
def list_adjustments(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    adjs = db.query(StockAdjustment).order_by(StockAdjustment.id.desc()).all()
    out = []
    for a in adjs:
        name, _, _, _ = resolve_item_meta(db, a.item_category, a.item_id)
        out.append(
            {
                "id": a.id,
                "adjustment_number": a.adjustment_number,
                "item_category": a.item_category,
                "item_id": a.item_id,
                "item_name": name,
                "quantity_delta_base": str(a.quantity_delta_base),
                "base_unit_code": a.base_unit_code,
                "reason": a.reason,
                "adjustment_date": a.adjustment_date.isoformat(),
                "status": a.status,
                "rejection_reason": a.rejection_reason,
            }
        )
    return out


@router.post("/adjustments", status_code=201)
def post_adjustment(
    payload: StockAdjustmentCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "PRODUCTION", "OWNER")),
):
    # Production users always create PENDING adjustments requiring Admin/Owner approval unless OWNER/ADMIN posts directly
    require_approval = payload.require_approval or actor.role.name == "PRODUCTION"
    adj = create_stock_adjustment(
        db,
        item_category=payload.item_category,
        item_id=payload.item_id,
        quantity_delta_base=payload.quantity_delta_base,
        reason=payload.reason,
        adjustment_date=payload.adjustment_date,
        user_id=actor.id,
        unit_cost_base=payload.unit_cost_base,
        require_approval=require_approval,
    )
    db.commit()
    return {
        "id": adj.id,
        "adjustment_number": adj.adjustment_number,
        "quantity_delta_base": str(adj.quantity_delta_base),
        "status": adj.status,
    }


@router.post("/adjustments/{adjustment_id}/approve")
def approve_adjustment_endpoint(
    adjustment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    adj = approve_stock_adjustment(db, adjustment_id, user_id=actor.id)
    db.commit()
    return {"id": adj.id, "adjustment_number": adj.adjustment_number, "status": adj.status}


@router.post("/adjustments/{adjustment_id}/reject")
def reject_adjustment_endpoint(
    adjustment_id: int,
    payload: StockAdjustmentRejectRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    adj = reject_stock_adjustment(db, adjustment_id, reason=payload.reason, user_id=actor.id)
    db.commit()
    return {"id": adj.id, "adjustment_number": adj.adjustment_number, "status": adj.status}
