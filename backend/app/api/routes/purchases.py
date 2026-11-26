from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.models.purchases import Purchase
from app.schemas.all import PurchaseCreate
from app.services.inventory_service import resolve_item_meta
from app.services.purchase_service import create_purchase, post_purchase

router = APIRouter(prefix="/purchases", tags=["Purchases"])


def _serialize_purchase(db: Session, p: Purchase) -> dict:
    return {
        "id": p.id,
        "purchase_number": p.purchase_number,
        "supplier_id": p.supplier_id,
        "supplier_name": p.supplier.name if p.supplier else "",
        "reference_number": p.reference_number,
        "purchase_date": p.purchase_date.isoformat(),
        "status": p.status,
        "total_amount": str(p.total_amount),
        "notes": p.notes,
        "items": [
            {
                "id": it.id,
                "item_category": it.item_category,
                "item_id": it.item_id,
                "item_name": resolve_item_meta(db, it.item_category, it.item_id)[0],
                "quantity": str(it.quantity),
                "unit_code": it.unit_code,
                "quantity_base": str(it.quantity_base),
                "base_unit_code": it.base_unit_code,
                "unit_rate": str(it.unit_rate),
                "line_total": str(it.line_total),
            }
            for it in p.items
        ],
    }


@router.get("")
def list_purchases(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    purchases = db.query(Purchase).order_by(Purchase.purchase_date.desc(), Purchase.id.desc()).all()
    return [_serialize_purchase(db, p) for p in purchases]


@router.post("", status_code=201)
def create_purchase_endpoint(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "PRODUCTION")),
):
    purchase = create_purchase(
        db,
        supplier_id=payload.supplier_id,
        purchase_date=payload.purchase_date,
        reference_number=payload.reference_number,
        notes=payload.notes,
        items=[it.model_dump() for it in payload.items],
        user_id=actor.id,
        post_immediately=payload.post_immediately,
    )
    db.commit()
    db.refresh(purchase)
    return _serialize_purchase(db, purchase)


@router.post("/{purchase_id}/post")
def post_purchase_endpoint(
    purchase_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "PRODUCTION")),
):
    purchase = post_purchase(db, purchase_id, user_id=actor.id)
    db.commit()
    db.refresh(purchase)
    return _serialize_purchase(db, purchase)
