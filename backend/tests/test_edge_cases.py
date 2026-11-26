from datetime import date
from decimal import Decimal
import pytest

from app.core.exceptions import ValidationError
from app.models.auth import User
from app.models.masters import Product, Unit
from app.services.bom_service import create_bom
from app.services.dispatch_service import create_dispatch
from app.services.inventory_service import get_current_stock_base
from app.services.invoice_service import cancel_invoice_with_credit_note, create_invoice_from_order
from app.services.order_service import approve_order, create_order
from app.services.production_service import create_production_run, reverse_production_run


def test_partial_dispatch_credit_note_bom_versioning_and_run_reversal(seeded_base):
    db, refs = seeded_base
    admin = db.query(User).filter_by(id=refs["users"]["admin"]).first()
    salesman_a = db.query(User).filter_by(id=refs["users"]["salesman_a"]).first()
    prod_user = db.query(User).filter_by(id=refs["users"]["production"]).first()

    # 1. Partial dispatch
    o1 = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("20"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="partial-disp-ord",
        submit_immediately=True,
        actor=salesman_a,
    )
    approve_order(db, o1.id, actor=admin)
    inv1 = create_invoice_from_order(db, order_id=o1.id, invoice_date=date(2026, 11, 2), user_id=admin.id)

    create_dispatch(
        db,
        invoice_id=inv1.id,
        dispatch_date=date(2026, 11, 2),
        reference_number="LR-PART-1",
        notes=None,
        items=[{"product_id": refs["product_id"], "quantity": Decimal("8")}],
        user_id=admin.id,
    )
    db.refresh(inv1)
    assert inv1.fulfilment_status == "PARTIALLY_DISPATCHED"
    assert get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"]) == Decimal("42.0000")

    # Cannot exceed remaining 12 packets
    with pytest.raises(ValidationError):
        create_dispatch(
            db,
            invoice_id=inv1.id,
            dispatch_date=date(2026, 11, 2),
            reference_number="LR-PART-BAD",
            notes=None,
            items=[{"product_id": refs["product_id"], "quantity": Decimal("15")}],
            user_id=admin.id,
        )

    # 2. Invoice cancellation + Credit Note (before dispatch)
    o2 = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("5"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="cancel-ord",
        submit_immediately=True,
        actor=salesman_a,
    )
    approve_order(db, o2.id, actor=admin)
    inv2 = create_invoice_from_order(db, order_id=o2.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    cn = cancel_invoice_with_credit_note(db, invoice_id=inv2.id, reason="Customer cancelled", credit_date=date(2026, 11, 2), user_id=admin.id)
    assert inv2.status == "CANCELLED"
    assert cn.total_amount == inv2.total_amount

    # 3. BOM versioning + new 500g product support without breaking 200g BOM
    pkt_unit = db.query(Unit).filter_by(code="packet").first()
    p500 = Product(
        name="Murukku 500 g",
        sku="FG-MRK-500G",
        pack_size_label="500 g",
        pack_weight_grams=Decimal("500"),
        packets_per_carton=10,
        selling_price=Decimal("120.00"),
        gst_rate=Decimal("5.00"),
        hsn_code="21069099",
        unit_id=pkt_unit.id,
        reorder_level=Decimal("20"),
    )
    db.add(p500)
    db.flush()
    bom500 = create_bom(
        db,
        product_id=p500.id,
        version="v1.0",
        batch_size_label="1 Batch (80 x 500g)",
        expected_output_qty=Decimal("80"),
        expected_output_unit_code="packet",
        effective_date=date(2026, 11, 2),
        is_active=True,
        notes="500 g pack variant",
        items=[
            {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "standard_quantity": Decimal("40"), "unit_code": "kg"},
        ],
        user_id=admin.id,
    )
    assert bom500.id != refs["bom_id"]

    # 4. Production run reversal restores materials and deducts FG
    flour_before = get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"])
    fg_before = get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"])
    run = create_production_run(
        db,
        product_id=refs["product_id"],
        bom_id=refs["bom_id"],
        batch_multiplier=Decimal("0.5"),
        production_date=date(2026, 11, 2),
        actual_good_output_qty=Decimal("100"),
        scrap_wastage_qty=Decimal("0"),
        supervisor_id=prod_user.id,
        notes="Half batch",
        material_consumptions=[
            {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "actual_qty": Decimal("20"), "unit_code": "kg"},
        ],
        user_id=prod_user.id,
        post_immediately=True,
    )
    reverse_production_run(db, run.id, reason="Test reversal", user_id=prod_user.id)
    db.commit()

    assert run.status == "REVERSED"
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"]) == flour_before
    assert get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"]) == fg_before
