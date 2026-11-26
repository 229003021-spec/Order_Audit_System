from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.models.production import BOM
from app.schemas.all import BOMCreate
from app.services.bom_service import activate_bom, create_bom
from app.services.inventory_service import resolve_item_meta

router = APIRouter(prefix="/boms", tags=["BOM"])


def _serialize_bom(db: Session, b: BOM) -> dict:
    return {
        "id": b.id,
        "product_id": b.product_id,
        "product_name": b.product.name if b.product else "",
        "version": b.version,
        "batch_size_label": b.batch_size_label,
        "expected_output_qty": str(b.expected_output_qty),
        "expected_output_unit_code": b.expected_output_unit_code,
        "effective_date": b.effective_date.isoformat(),
        "is_active": b.is_active,
        "notes": b.notes,
        "items": [
            {
                "id": it.id,
                "item_category": it.item_category,
                "item_id": it.item_id,
                "item_name": resolve_item_meta(db, it.item_category, it.item_id)[0],
                "standard_quantity": str(it.standard_quantity),
                "unit_code": it.unit_code,
                "standard_quantity_base": str(it.standard_quantity_base),
                "base_unit_code": it.base_unit_code,
            }
            for it in b.items
        ],
    }


@router.get("")
def list_boms(
    product_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    q = db.query(BOM)
    if product_id is not None:
        q = q.filter(BOM.product_id == product_id)
    boms = q.order_by(BOM.product_id.asc(), BOM.id.desc()).all()
    return [_serialize_bom(db, b) for b in boms]


@router.post("", status_code=201)
def create_bom_endpoint(
    payload: BOMCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    bom = create_bom(
        db,
        product_id=payload.product_id,
        version=payload.version,
        batch_size_label=payload.batch_size_label,
        expected_output_qty=payload.expected_output_qty,
        expected_output_unit_code=payload.expected_output_unit_code,
        effective_date=payload.effective_date,
        is_active=payload.is_active,
        notes=payload.notes,
        items=[it.model_dump() for it in payload.items],
        user_id=actor.id,
    )
    db.commit()
    db.refresh(bom)
    return _serialize_bom(db, bom)


@router.post("/{bom_id}/activate")
def activate_bom_endpoint(
    bom_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    bom = activate_bom(db, bom_id, user_id=actor.id)
    db.commit()
    db.refresh(bom)
    return _serialize_bom(db, bom)
