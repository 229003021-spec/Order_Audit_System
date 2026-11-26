from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.models.auth import User
from app.models.sales import Order
from app.schemas.all import OrderCreate, OrderEditInput, OrderRejectRequest
from app.services.order_service import (
    admin_edit_order,
    approve_order,
    check_order_stock_availability,
    create_order,
    reject_order,
    submit_order,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


def _serialize_order(db: Session, o: Order) -> dict:
    avail = check_order_stock_availability(db, o)
    return {
        "id": o.id,
        "order_number": o.order_number,
        "idempotency_key": o.idempotency_key,
        "customer_id": o.customer_id,
        "customer_name": o.customer.name if o.customer else "",
        "customer_state": o.customer.state if o.customer else "",
        "customer_type": o.customer.customer_type if o.customer else "",
        "salesman_id": o.salesman_id,
        "salesman_name": o.salesman.full_name if o.salesman else "",
        "order_date": o.order_date.isoformat(),
        "status": o.status,
        "subtotal_amount": str(o.subtotal_amount),
        "notes": o.notes,
        "rejection_reason": o.rejection_reason,
        "items": [
            {
                "id": it.id,
                "product_id": it.product_id,
                "product_name": it.product.name if it.product else "",
                "quantity": str(it.quantity),
                "unit_code": it.unit_code,
                "unit_price": str(it.unit_price),
                "line_total": str(it.line_total),
            }
            for it in o.items
        ],
        "stock_availability": [
            {
                "product_id": a["product_id"],
                "product_name": a["product_name"],
                "requested_qty": str(a["requested_qty"]),
                "available_qty": str(a["available_qty"]),
                "shortage_qty": str(a["shortage_qty"]),
                "is_sufficient": a["is_sufficient"],
            }
            for a in avail
        ],
        "has_stock_shortage": any(not a["is_sufficient"] for a in avail),
    }


@router.get("")
def list_orders(
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SALESMAN", "ADMIN", "AUDITOR", "OWNER")),
):
    q = db.query(Order)
    if actor.role.name == "SALESMAN":
        q = q.filter(Order.salesman_id == actor.id)
    orders = q.order_by(Order.order_date.desc(), Order.id.desc()).all()
    return [_serialize_order(db, o) for o in orders]


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if actor.role.name == "SALESMAN" and order.salesman_id != actor.id:
        raise PermissionDeniedError("Cannot view another salesman's order")
    return _serialize_order(db, order)


@router.post("", status_code=201)
def create_order_endpoint(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SALESMAN", "ADMIN")),
):
    order = create_order(
        db,
        customer_id=payload.customer_id,
        salesman_id=actor.id,
        order_date=payload.order_date,
        items=[it.model_dump() for it in payload.items],
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
        submit_immediately=payload.submit_immediately,
        actor=actor,
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


@router.post("/{order_id}/submit")
def submit_order_endpoint(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("SALESMAN", "ADMIN")),
):
    order = submit_order(db, order_id, actor=actor)
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


@router.put("/{order_id}/edit")
def edit_order_endpoint(
    order_id: int,
    payload: OrderEditInput,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    order = admin_edit_order(
        db,
        order_id,
        items=[it.model_dump() for it in payload.items],
        notes=payload.notes,
        actor=actor,
    )
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


@router.post("/{order_id}/approve")
def approve_order_endpoint(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    order = approve_order(db, order_id, actor=actor)
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


@router.post("/{order_id}/reject")
def reject_order_endpoint(
    order_id: int,
    payload: OrderRejectRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    order = reject_order(db, order_id, reason=payload.reason, actor=actor)
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)
