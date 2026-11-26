from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.models.sales import Dispatch
from app.schemas.all import DispatchCreateRequest
from app.services.dispatch_service import create_dispatch

router = APIRouter(prefix="/dispatches", tags=["Dispatches"])


def _serialize_dispatch(d: Dispatch) -> dict:
    return {
        "id": d.id,
        "dispatch_number": d.dispatch_number,
        "invoice_id": d.invoice_id,
        "invoice_number": d.invoice.invoice_number if d.invoice else "",
        "customer_name": d.invoice.customer.name if d.invoice and d.invoice.customer else "",
        "dispatch_date": d.dispatch_date.isoformat(),
        "reference_number": d.reference_number,
        "status": d.status,
        "notes": d.notes,
        "items": [
            {
                "id": it.id,
                "product_id": it.product_id,
                "product_name": it.product.name if it.product else "",
                "quantity": str(it.quantity),
                "unit_code": it.unit_code,
            }
            for it in d.items
        ],
    }


@router.get("")
def list_dispatches(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER", "PRODUCTION")),
):
    dispatches = db.query(Dispatch).order_by(Dispatch.dispatch_date.desc(), Dispatch.id.desc()).all()
    return [_serialize_dispatch(d) for d in dispatches]


@router.post("", status_code=201)
def create_dispatch_endpoint(
    payload: DispatchCreateRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    try:
        dispatch = create_dispatch(
            db,
            invoice_id=payload.invoice_id,
            dispatch_date=payload.dispatch_date,
            reference_number=payload.reference_number,
            notes=payload.notes,
            items=[it.model_dump() for it in payload.items] if payload.items else None,
            user_id=actor.id,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(dispatch)
    return _serialize_dispatch(dispatch)
