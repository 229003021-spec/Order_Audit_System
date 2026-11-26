from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.models.auth import User
from app.models.sales import Invoice, Order
from app.schemas.all import InvoiceCancelRequest, InvoiceCreateRequest
from app.services.invoice_service import cancel_invoice_with_credit_note, create_invoice_from_order
from app.services.pdf_service import generate_invoice_pdf

router = APIRouter(prefix="/invoices", tags=["Invoices"])


def _serialize_invoice(inv: Invoice) -> dict:
    outstanding = inv.total_amount - inv.paid_amount
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "financial_year": inv.financial_year,
        "order_id": inv.order_id,
        "order_number": inv.order.order_number if inv.order else "",
        "customer_id": inv.customer_id,
        "customer_name": inv.customer.name if inv.customer else "",
        "customer_gstin": inv.customer.gstin if inv.customer else None,
        "invoice_date": inv.invoice_date.isoformat(),
        "due_date": inv.due_date.isoformat(),
        "supply_type": inv.supply_type,
        "place_of_supply_state": inv.place_of_supply_state,
        "place_of_supply_code": inv.place_of_supply_code,
        "taxable_value": str(inv.taxable_value),
        "cgst_amount": str(inv.cgst_amount),
        "sgst_amount": str(inv.sgst_amount),
        "igst_amount": str(inv.igst_amount),
        "total_amount": str(inv.total_amount),
        "paid_amount": str(inv.paid_amount),
        "outstanding_amount": str(outstanding),
        "status": inv.status,
        "fulfilment_status": inv.fulfilment_status,
        "items": [
            {
                "id": it.id,
                "product_id": it.product_id,
                "product_name": it.product_name,
                "hsn_code": it.hsn_code,
                "quantity": str(it.quantity),
                "dispatched_quantity": str(it.dispatched_quantity),
                "unit_code": it.unit_code,
                "unit_price": str(it.unit_price),
                "taxable_value": str(it.taxable_value),
                "gst_rate": str(it.gst_rate),
                "cgst_amount": str(it.cgst_amount),
                "sgst_amount": str(it.sgst_amount),
                "igst_amount": str(it.igst_amount),
                "line_total": str(it.line_total),
            }
            for it in inv.items
        ],
    }


@router.get("")
def list_invoices(
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER", "SALESMAN")),
):
    q = db.query(Invoice)
    if actor.role.name == "SALESMAN":
        q = q.join(Order).filter(Order.salesman_id == actor.id)
    invoices = q.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()).all()
    return [_serialize_invoice(inv) for inv in invoices]


@router.post("", status_code=201)
def create_invoice_endpoint(
    payload: InvoiceCreateRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    inv = create_invoice_from_order(
        db,
        order_id=payload.order_id,
        invoice_date=payload.invoice_date,
        user_id=actor.id,
    )
    db.commit()
    db.refresh(inv)
    return _serialize_invoice(inv)


@router.get("/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER", "SALESMAN")),
):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise NotFoundError(f"Invoice id={invoice_id} not found")
    if actor.role.name == "SALESMAN" and inv.order and inv.order.salesman_id != actor.id:
        raise PermissionDeniedError("Cannot download another salesman's invoice")
    pdf_bytes = generate_invoice_pdf(db, inv)
    safe_name = inv.invoice_number.replace("/", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
    )


@router.post("/{invoice_id}/cancel")
def cancel_invoice_endpoint(
    invoice_id: int,
    payload: InvoiceCancelRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN")),
):
    cn = cancel_invoice_with_credit_note(
        db,
        invoice_id=invoice_id,
        reason=payload.reason,
        credit_date=payload.credit_date,
        user_id=actor.id,
    )
    db.commit()
    return {
        "credit_note_id": cn.id,
        "credit_note_number": cn.credit_note_number,
        "total_amount": str(cn.total_amount),
    }
