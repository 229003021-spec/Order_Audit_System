from datetime import date
from decimal import Decimal
import pytest

from app.core.exceptions import InsufficientStockError
from app.models.auth import User
from app.services.dispatch_service import create_dispatch
from app.services.gst_service import compute_gst_breakdown
from app.services.inventory_service import get_current_stock_base
from app.services.invoice_service import create_invoice_from_order
from app.services.order_service import approve_order, create_order
from app.services.payment_service import get_customer_receivables_and_ageing, record_payment


def test_gst_intra_and_interstate_calculations():
    intra = compute_gst_breakdown(
        taxable_value=Decimal("7500.00"),
        gst_rate=Decimal("5.00"),
        supplier_state="Tamil Nadu",
        supplier_state_code="33",
        customer_state="Tamil Nadu",
        customer_state_code="33",
    )
    assert intra["supply_type"] == "INTRA_STATE"
    assert intra["cgst_amount"] == Decimal("187.50")
    assert intra["sgst_amount"] == Decimal("187.50")
    assert intra["igst_amount"] == Decimal("0.00")
    assert intra["line_total"] == Decimal("7875.00")

    inter = compute_gst_breakdown(
        taxable_value=Decimal("6000.00"),
        gst_rate=Decimal("5.00"),
        supplier_state="Tamil Nadu",
        supplier_state_code="33",
        customer_state="Karnataka",
        customer_state_code="29",
    )
    assert inter["supply_type"] == "INTER_STATE"
    assert inter["cgst_amount"] == Decimal("0.00")
    assert inter["sgst_amount"] == Decimal("0.00")
    assert inter["igst_amount"] == Decimal("300.00")
    assert inter["line_total"] == Decimal("6300.00")


def test_order_invoice_numbering_dispatch_payment_and_idempotency(seeded_base):
    db, refs = seeded_base
    salesman_a = db.query(User).filter_by(id=refs["users"]["salesman_a"]).first()
    admin = db.query(User).filter_by(id=refs["users"]["admin"]).first()

    # Duplicate order idempotency returns same order without duplicating
    o1 = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("20"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="dup-order-1",
        submit_immediately=True,
        actor=salesman_a,
    )
    o2 = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("20"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="dup-order-1",
        submit_immediately=True,
        actor=salesman_a,
    )
    assert o1.id == o2.id

    # Second order within stock (50 opening FG >= 20 + 15)
    o3 = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("15"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="order-2",
        submit_immediately=True,
        actor=salesman_a,
    )

    approve_order(db, o1.id, actor=admin)
    approve_order(db, o3.id, actor=admin)

    inv1 = create_invoice_from_order(db, order_id=o1.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    inv2 = create_invoice_from_order(db, order_id=o3.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    assert inv1.invoice_number == "FF/2026-27/0001"
    assert inv2.invoice_number == "FF/2026-27/0002"

    # Dispatch inv1 -> FG drops from 50 to 30
    create_dispatch(db, invoice_id=inv1.id, dispatch_date=date(2026, 11, 2), reference_number="LR1", notes=None, items=None, user_id=admin.id)
    assert get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"]) == Decimal("30.0000")

    # Payment allocation & outstanding balance
    # inv1 total = 20 * 50 * 1.05 = 1050.00; pay 600 -> outstanding = 450
    record_payment(
        db,
        customer_id=refs["retailer_a_id"],
        payment_date=date(2026, 11, 2),
        amount=Decimal("600.00"),
        payment_method="UPI",
        transaction_reference="UPI123",
        notes=None,
        allocations=[{"invoice_id": inv1.id, "amount": Decimal("600.00")}],
        user_id=admin.id,
    )
    db.commit()

    ageing = get_customer_receivables_and_ageing(db, as_of_date=date(2026, 11, 10))
    ret_a = next(a for a in ageing if a["customer_id"] == refs["retailer_a_id"])
    # inv1 (1050) + inv2 (787.50) - 600 = 1237.50
    assert ret_a["total_outstanding"] == Decimal("1237.50")

    # Insufficient stock approval check
    salesman_b = db.query(User).filter_by(id=refs["users"]["salesman_b"]).first()
    o_big = create_order(
        db,
        customer_id=refs["distributor_b_id"],
        salesman_id=salesman_b.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("100"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="big-order",
        submit_immediately=True,
        actor=salesman_b,
    )
    with pytest.raises(InsufficientStockError):
        approve_order(db, o_big.id, actor=admin)
