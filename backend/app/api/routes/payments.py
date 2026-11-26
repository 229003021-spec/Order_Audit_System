from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.models.finance import Payment
from app.schemas.all import PaymentCreateRequest
from app.services.payment_service import (
    get_customer_receivables_and_ageing,
    get_invoice_wise_outstanding,
    record_payment,
)

router = APIRouter(prefix="/payments", tags=["Payments"])


def _serialize_payment(p: Payment) -> dict:
    return {
        "id": p.id,
        "payment_number": p.payment_number,
        "customer_id": p.customer_id,
        "customer_name": p.customer.name if p.customer else "",
        "payment_date": p.payment_date.isoformat(),
        "amount": str(p.amount),
        "allocated_amount": str(p.allocated_amount),
        "payment_method": p.payment_method,
        "transaction_reference": p.transaction_reference,
        "notes": p.notes,
        "allocations": [
            {
                "invoice_id": a.invoice_id,
                "invoice_number": a.invoice.invoice_number if a.invoice else "",
                "amount": str(a.amount),
            }
            for a in p.allocations
        ],
    }


@router.get("")
def list_payments(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER")),
):
    payments = db.query(Payment).order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    return [_serialize_payment(p) for p in payments]


@router.post("", status_code=201)
def create_payment_endpoint(
    payload: PaymentCreateRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    payment = record_payment(
        db,
        customer_id=payload.customer_id,
        payment_date=payload.payment_date,
        amount=payload.amount,
        payment_method=payload.payment_method,
        transaction_reference=payload.transaction_reference,
        notes=payload.notes,
        allocations=[a.model_dump() for a in payload.allocations] if payload.allocations else None,
        user_id=actor.id,
    )
    db.commit()
    db.refresh(payment)
    return _serialize_payment(payment)


@router.get("/receivables")
def receivables_ageing(
    as_of_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER")),
):
    rows = get_customer_receivables_and_ageing(db, as_of_date=as_of_date)
    return [{k: (str(v) if not isinstance(v, (int, str)) else v) for k, v in r.items()} for r in rows]


@router.get("/invoice-outstanding")
def invoice_outstanding(
    as_of_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER")),
):
    return get_invoice_wise_outstanding(db, as_of_date=as_of_date)
