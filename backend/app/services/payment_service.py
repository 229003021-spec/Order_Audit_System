from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.finance import Payment, PaymentAllocation
from app.models.masters import Customer
from app.models.sales import Invoice
from app.services.audit_service import log_audit
from app.services.unit_conversion import quantize_money


def record_payment(
    db: Session,
    *,
    customer_id: int,
    payment_date: date,
    amount: Decimal,
    payment_method: str,
    transaction_reference: Optional[str],
    notes: Optional[str],
    allocations: Optional[list[dict]],
    user_id: Optional[int],
) -> Payment:
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.is_active.is_(True)).first()
    if not customer:
        raise NotFoundError(f"Customer id={customer_id} not found")

    pay_amt = quantize_money(Decimal(amount))
    if pay_amt <= Decimal("0"):
        raise ValidationError("Payment amount must be positive")

    count = db.query(func.count(Payment.id)).scalar() or 0
    payment_number = f"PAY-{payment_date.strftime('%Y%m%d')}-{count + 1:04d}"

    payment = Payment(
        payment_number=payment_number,
        customer_id=customer_id,
        payment_date=payment_date,
        amount=pay_amt,
        allocated_amount=Decimal("0.00"),
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        notes=notes,
        created_by=user_id,
    )
    db.add(payment)
    db.flush()

    allocated_total = Decimal("0.00")

    # If allocations omitted, auto-allocate FIFO across open invoices for this customer
    if allocations:
        alloc_list = allocations
    else:
        open_invoices = (
            db.query(Invoice)
            .filter(
                Invoice.customer_id == customer_id,
                Invoice.status == "POSTED",
                Invoice.total_amount > Invoice.paid_amount,
            )
            .order_by(Invoice.invoice_date.asc(), Invoice.id.asc())
            .all()
        )
        remaining_to_alloc = pay_amt
        alloc_list = []
        for inv in open_invoices:
            if remaining_to_alloc <= Decimal("0"):
                break
            inv_out = quantize_money(Decimal(inv.total_amount) - Decimal(inv.paid_amount))
            take = min(remaining_to_alloc, inv_out)
            if take > Decimal("0"):
                alloc_list.append({"invoice_id": inv.id, "amount": take})
                remaining_to_alloc = quantize_money(remaining_to_alloc - take)

    for alloc in alloc_list:
        inv = db.query(Invoice).filter(Invoice.id == alloc["invoice_id"], Invoice.customer_id == customer_id).first()
        if not inv:
            raise NotFoundError(f"Invoice id={alloc['invoice_id']} for customer id={customer_id} not found")
        if inv.status != "POSTED":
            raise ValidationError(f"Cannot allocate payment to cancelled invoice {inv.invoice_number}")

        alloc_amt = quantize_money(Decimal(alloc["amount"]))
        if alloc_amt <= Decimal("0"):
            raise ValidationError("Allocation amount must be positive")

        outstanding = quantize_money(Decimal(inv.total_amount) - Decimal(inv.paid_amount))
        if alloc_amt > outstanding:
            raise ValidationError(
                f"Allocation INR {alloc_amt} exceeds invoice {inv.invoice_number} outstanding balance INR {outstanding}"
            )

        if quantize_money(allocated_total + alloc_amt) > pay_amt:
            raise ValidationError("Total allocations exceed payment amount")

        inv.paid_amount = quantize_money(Decimal(inv.paid_amount) + alloc_amt)
        allocated_total = quantize_money(allocated_total + alloc_amt)
        db.add(PaymentAllocation(payment_id=payment.id, invoice_id=inv.id, amount=alloc_amt))

    payment.allocated_amount = allocated_total
    db.flush()

    log_audit(
        db,
        user_id=user_id,
        action="PAYMENT_RECORDED",
        entity_type="Payment",
        entity_id=payment.id,
        new_values={
            "payment_number": payment_number,
            "customer_id": customer_id,
            "amount": str(pay_amt),
            "allocated_amount": str(allocated_total),
        },
    )
    return payment


def get_customer_receivables_and_ageing(db: Session, as_of_date: Optional[date] = None) -> list[dict]:
    ref_date = as_of_date or date.today()
    invoices = (
        db.query(Invoice)
        .filter(Invoice.status == "POSTED")
        .order_by(Invoice.customer_id.asc(), Invoice.invoice_date.asc())
        .all()
    )

    by_customer: dict[int, dict] = {}
    for inv in invoices:
        outstanding = quantize_money(Decimal(inv.total_amount) - Decimal(inv.paid_amount))
        cust_id = inv.customer_id
        if cust_id not in by_customer:
            by_customer[cust_id] = {
                "customer_id": cust_id,
                "customer_name": inv.customer.name if inv.customer else f"Customer #{cust_id}",
                "customer_type": inv.customer.customer_type if inv.customer else "",
                "total_invoiced": Decimal("0.00"),
                "total_paid": Decimal("0.00"),
                "total_outstanding": Decimal("0.00"),
                "bucket_0_30": Decimal("0.00"),
                "bucket_31_60": Decimal("0.00"),
                "bucket_61_90": Decimal("0.00"),
                "bucket_above_90": Decimal("0.00"),
            }
        entry = by_customer[cust_id]
        entry["total_invoiced"] = quantize_money(entry["total_invoiced"] + Decimal(inv.total_amount))
        entry["total_paid"] = quantize_money(entry["total_paid"] + Decimal(inv.paid_amount))
        entry["total_outstanding"] = quantize_money(entry["total_outstanding"] + outstanding)

        if outstanding > Decimal("0"):
            # Ageing is computed from invoice due_date (0-30 includes current/not-yet-overdue invoices)
            age_days = max(0, (ref_date - inv.due_date).days)
            if age_days <= 30:
                entry["bucket_0_30"] = quantize_money(entry["bucket_0_30"] + outstanding)
            elif age_days <= 60:
                entry["bucket_31_60"] = quantize_money(entry["bucket_31_60"] + outstanding)
            elif age_days <= 90:
                entry["bucket_61_90"] = quantize_money(entry["bucket_61_90"] + outstanding)
            else:
                entry["bucket_above_90"] = quantize_money(entry["bucket_above_90"] + outstanding)

    return list(by_customer.values())


def get_invoice_wise_outstanding(db: Session, as_of_date: Optional[date] = None) -> list[dict]:
    ref_date = as_of_date or date.today()
    invoices = (
        db.query(Invoice)
        .filter(Invoice.status == "POSTED")
        .order_by(Invoice.due_date.asc(), Invoice.id.asc())
        .all()
    )
    rows = []
    for inv in invoices:
        outstanding = quantize_money(Decimal(inv.total_amount) - Decimal(inv.paid_amount))
        overdue_days = max(0, (ref_date - inv.due_date).days) if outstanding > Decimal("0") else 0
        rows.append(
            {
                "invoice_id": inv.id,
                "invoice_number": inv.invoice_number,
                "customer_id": inv.customer_id,
                "customer_name": inv.customer.name if inv.customer else "",
                "invoice_date": inv.invoice_date.isoformat(),
                "due_date": inv.due_date.isoformat(),
                "total_amount": str(inv.total_amount),
                "paid_amount": str(inv.paid_amount),
                "outstanding_amount": str(outstanding),
                "overdue_days": overdue_days,
            }
        )
    return rows
