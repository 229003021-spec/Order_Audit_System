from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.models.production import ProductionRun
from app.schemas.all import ProductionExpenseInput, ProductionReverseRequest, ProductionRunCreate
from app.services.costing_service import get_production_costing_summary
from app.services.inventory_service import resolve_item_meta
from app.services.production_service import (
    add_production_expense,
    create_production_run,
    post_production_run,
    reverse_production_run,
)

router = APIRouter(prefix="/production", tags=["Production"])


def _serialize_run(db: Session, r: ProductionRun) -> dict:
    planned = Decimal(r.planned_output_qty or 0)
    scrap = Decimal(r.scrap_wastage_qty or 0)
    wastage_pct = (
        (scrap / planned * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if planned > Decimal("0")
        else Decimal("0.00")
    )
    return {
        "id": r.id,
        "run_number": r.run_number,
        "product_id": r.product_id,
        "product_name": r.product.name if r.product else "",
        "bom_id": r.bom_id,
        "bom_version": r.bom.version if r.bom else "",
        "batch_multiplier": str(r.batch_multiplier),
        "planned_output_qty": str(r.planned_output_qty),
        "actual_good_output_qty": str(r.actual_good_output_qty),
        "scrap_wastage_qty": str(r.scrap_wastage_qty),
        "wastage_pct": str(wastage_pct),
        "yield_variance_pct": str(r.yield_variance_pct),
        "has_variance_alert": r.has_variance_alert,
        "variance_alert_summary": r.variance_alert_summary,
        "production_date": r.production_date.isoformat(),
        "supervisor_name": r.supervisor.full_name if r.supervisor else None,
        "status": r.status,
        "notes": r.notes,
        "raw_material_cost": str(r.raw_material_cost),
        "packaging_cost": str(r.packaging_cost),
        "labour_cost": str(r.labour_cost),
        "overhead_cost": str(r.overhead_cost),
        "total_production_cost": str(r.total_production_cost),
        "cost_per_good_unit": str(r.cost_per_good_unit),
        "material_issues": [
            {
                "id": iss.id,
                "item_category": iss.item_category,
                "item_id": iss.item_id,
                "item_name": resolve_item_meta(db, iss.item_category, iss.item_id)[0],
                "planned_qty": str(iss.planned_qty),
                "actual_qty": str(iss.actual_qty),
                "damaged_qty": str(iss.damaged_qty),
                "unit_code": iss.unit_code,
                "variance_pct": str(iss.variance_pct),
                "exceeds_tolerance": iss.exceeds_tolerance,
                "total_cost": str(iss.total_cost),
            }
            for iss in r.material_issues
        ],
        "expenses": [
            {
                "id": exp.id,
                "expense_type": exp.expense_type,
                "description": exp.description,
                "amount": str(exp.amount),
                "expense_date": exp.expense_date.isoformat(),
            }
            for exp in r.expenses
        ],
    }


@router.get("/runs")
def list_runs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    runs = db.query(ProductionRun).order_by(ProductionRun.production_date.desc(), ProductionRun.id.desc()).all()
    return [_serialize_run(db, r) for r in runs]


@router.post("/runs", status_code=201)
def create_run_endpoint(
    payload: ProductionRunCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("PRODUCTION", "ADMIN")),
):
    try:
        run = create_production_run(
            db,
            product_id=payload.product_id,
            bom_id=payload.bom_id,
            batch_multiplier=payload.batch_multiplier,
            production_date=payload.production_date,
            actual_good_output_qty=payload.actual_good_output_qty,
            scrap_wastage_qty=payload.scrap_wastage_qty,
            supervisor_id=payload.supervisor_id or actor.id,
            notes=payload.notes,
            material_consumptions=[m.model_dump() for m in payload.material_consumptions],
            expenses=[e.model_dump() for e in payload.expenses] if payload.expenses else None,
            idempotency_key=payload.idempotency_key,
            user_id=actor.id,
            post_immediately=payload.post_immediately,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(run)
    return _serialize_run(db, run)


@router.post("/runs/{run_id}/post")
def post_run_endpoint(
    run_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("PRODUCTION", "ADMIN")),
):
    try:
        run = post_production_run(db, run_id, user_id=actor.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(run)
    return _serialize_run(db, run)


@router.post("/runs/{run_id}/expenses", status_code=201)
def add_expense_endpoint(
    run_id: int,
    payload: ProductionExpenseInput,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("PRODUCTION", "ADMIN")),
):
    exp = add_production_expense(
        db,
        run_id=run_id,
        expense_type=payload.expense_type,
        description=payload.description,
        amount=payload.amount,
        expense_date=payload.expense_date,
        user_id=actor.id,
    )
    db.commit()
    return {"id": exp.id, "amount": str(exp.amount)}


@router.post("/runs/{run_id}/reverse")
def reverse_run_endpoint(
    run_id: int,
    payload: ProductionReverseRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("PRODUCTION", "ADMIN")),
):
    try:
        run = reverse_production_run(db, run_id, reason=payload.reason, user_id=actor.id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(run)
    return _serialize_run(db, run)


@router.get("/costing")
def production_costing_endpoint(
    run_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    return get_production_costing_summary(db, run_id=run_id)
