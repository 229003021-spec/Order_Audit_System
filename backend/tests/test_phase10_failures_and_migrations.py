from datetime import date, timedelta
from decimal import Decimal
import os
import subprocess
import sys
import pytest

from app.core.exceptions import InsufficientStockError, NotFoundError, PermissionDeniedError, ValidationError
from app.models.auth import User
from app.models.inventory import StockBatch
from app.models.masters import Product, Unit
from app.services.bom_service import create_bom
from app.services.dispatch_service import create_dispatch
from app.services.inventory_service import (
    approve_stock_adjustment,
    create_stock_adjustment,
    get_current_stock_base,
    record_stock_movement,
)
from app.services.invoice_service import cancel_invoice_with_credit_note, create_invoice_from_order
from app.services.order_service import approve_order, create_order
from app.services.payment_service import get_customer_receivables_and_ageing, record_payment
from app.services.production_service import create_production_run
from tests.conftest import login_token


def test_failure_cases_1_to_12(client, seeded_base):
    db, refs = seeded_base
    salesman_a = db.query(User).filter_by(id=refs["users"]["salesman_a"]).first()
    salesman_b = db.query(User).filter_by(id=refs["users"]["salesman_b"]).first()
    admin = db.query(User).filter_by(id=refs["users"]["admin"]).first()
    prod_user = db.query(User).filter_by(id=refs["users"]["production"]).first()

    # 1. Insufficient raw-material stock
    with pytest.raises(InsufficientStockError):
        create_production_run(
            db,
            product_id=refs["product_id"],
            bom_id=refs["bom_id"],
            batch_multiplier=Decimal("1"),
            production_date=date(2026, 11, 2),
            actual_good_output_qty=Decimal("200"),
            scrap_wastage_qty=Decimal("0"),
            supervisor_id=prod_user.id,
            notes=None,
            material_consumptions=[
                {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "actual_qty": Decimal("500"), "unit_code": "kg"},
            ],
            user_id=prod_user.id,
            post_immediately=True,
        )
    db.rollback()

    # 2. Insufficient packaging stock
    with pytest.raises(InsufficientStockError):
        create_production_run(
            db,
            product_id=refs["product_id"],
            bom_id=refs["bom_id"],
            batch_multiplier=Decimal("1"),
            production_date=date(2026, 11, 2),
            actual_good_output_qty=Decimal("200"),
            scrap_wastage_qty=Decimal("0"),
            supervisor_id=prod_user.id,
            notes=None,
            material_consumptions=[
                {"item_category": "PACKAGING_MATERIAL", "item_id": refs["pouch_id"], "actual_qty": Decimal("900"), "unit_code": "piece"},
            ],
            user_id=prod_user.id,
            post_immediately=True,
        )
    db.rollback()

    # 6. Concurrent / repeated dispatch attempts against same invoice cannot over-dispatch
    ord_ok = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("10"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="disp-race-ord",
        submit_immediately=True,
        actor=salesman_a,
    )
    approve_order(db, ord_ok.id, actor=admin)
    inv_ok = create_invoice_from_order(db, order_id=ord_ok.id, invoice_date=date(2026, 11, 2), user_id=admin.id)

    create_dispatch(db, invoice_id=inv_ok.id, dispatch_date=date(2026, 11, 2), reference_number="D1", notes=None, items=None, user_id=admin.id)
    with pytest.raises(ValidationError):
        create_dispatch(db, invoice_id=inv_ok.id, dispatch_date=date(2026, 11, 2), reference_number="D2", notes=None, items=None, user_id=admin.id)

    # 8. Invalid invoice data: cannot invoice unapproved order, cannot double invoice, cannot cancel dispatched invoice
    ord_draft = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("5"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="draft-ord",
        submit_immediately=False,
        actor=salesman_a,
    )
    with pytest.raises(ValidationError):
        create_invoice_from_order(db, order_id=ord_draft.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    with pytest.raises(ValidationError):
        create_invoice_from_order(db, order_id=ord_ok.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    with pytest.raises(ValidationError):
        cancel_invoice_with_credit_note(db, invoice_id=inv_ok.id, reason="Invalid", credit_date=date(2026, 11, 2), user_id=admin.id)

    # 9. Unauthorized API access & Salesman isolation + server-side price tampering
    assert client.get("/api/v1/orders").status_code == 401
    with pytest.raises(PermissionDeniedError):
        create_order(
            db,
            customer_id=refs["retailer_a_id"],
            salesman_id=salesman_b.id,
            order_date=date(2026, 11, 2),
            items=[{"product_id": refs["product_id"], "quantity": Decimal("5"), "unit_code": "packet"}],
            notes=None,
            idempotency_key="cross-cust",
            submit_immediately=True,
            actor=salesman_b,
        )
    with pytest.raises(PermissionDeniedError):
        create_order(
            db,
            customer_id=refs["retailer_a_id"],
            salesman_id=salesman_a.id,
            order_date=date(2026, 11, 2),
            items=[{"product_id": refs["product_id"], "quantity": Decimal("5"), "unit_code": "packet", "unit_price": Decimal("1.00")}],
            notes=None,
            idempotency_key="price-tamper",
            submit_immediately=True,
            actor=salesman_a,
        )

    # 11. Invalid payment amount (<= 0 and overpayment > outstanding)
    with pytest.raises(ValidationError):
        record_payment(
            db,
            customer_id=refs["retailer_a_id"],
            payment_date=date(2026, 11, 2),
            amount=Decimal("-50.00"),
            payment_method="CASH",
            transaction_reference=None,
            notes=None,
            allocations=None,
            user_id=admin.id,
        )
    with pytest.raises(ValidationError):
        record_payment(
            db,
            customer_id=refs["retailer_a_id"],
            payment_date=date(2026, 11, 2),
            amount=Decimal("99999.00"),
            payment_method="NEFT",
            transaction_reference="OVERPAY",
            notes=None,
            allocations=[{"invoice_id": inv_ok.id, "amount": Decimal("99999.00")}],
            user_id=admin.id,
        )

    # 12. Incorrect BOM version (nonexistent BOM or BOM belonging to different product)
    pkt_unit = db.query(Unit).filter_by(code="packet").first()
    other_prod = Product(
        name="Mixture 200 g",
        sku="FG-MIX-200G",
        pack_size_label="200 g",
        pack_weight_grams=Decimal("200"),
        packets_per_carton=20,
        selling_price=Decimal("45.00"),
        gst_rate=Decimal("5.00"),
        hsn_code="21069099",
        unit_id=pkt_unit.id,
    )
    db.add(other_prod)
    db.flush()
    other_bom = create_bom(
        db,
        product_id=other_prod.id,
        version="v1.0",
        batch_size_label="1 Batch",
        expected_output_qty=Decimal("100"),
        expected_output_unit_code="packet",
        effective_date=date(2026, 11, 1),
        is_active=True,
        notes=None,
        items=[{"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "standard_quantity": Decimal("20"), "unit_code": "kg"}],
        user_id=admin.id,
    )
    with pytest.raises(NotFoundError):
        create_production_run(
            db,
            product_id=refs["product_id"],
            bom_id=other_bom.id,  # wrong product's BOM!
            batch_multiplier=Decimal("1"),
            production_date=date(2026, 11, 2),
            actual_good_output_qty=Decimal("100"),
            scrap_wastage_qty=Decimal("0"),
            supervisor_id=prod_user.id,
            notes=None,
            material_consumptions=[],
            user_id=prod_user.id,
        )


def test_fefo_batches_adjustment_approval_and_due_date_ageing(seeded_base):
    db, refs = seeded_base
    admin = db.query(User).filter_by(id=refs["users"]["admin"]).first()
    salesman_a = db.query(User).filter_by(id=refs["users"]["salesman_a"]).first()
    prod_user = db.query(User).filter_by(id=refs["users"]["production"]).first()

    # FEFO test: receive two batches with different expiry dates
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=refs["spice_id"],
        quantity_delta_base=Decimal("1000"),
        movement_type="PURCHASE_RECEIPT",
        source_document_type="PURCHASE",
        source_document_id=801,
        transaction_date=date(2026, 11, 2),
        created_by=admin.id,
        unit_cost_base=Decimal("0.200000"),
        batch_number="SPICE-LATE-EXP",
        expiry_date=date(2027, 12, 31),
    )
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=refs["spice_id"],
        quantity_delta_base=Decimal("1000"),
        movement_type="PURCHASE_RECEIPT",
        source_document_type="PURCHASE",
        source_document_id=802,
        transaction_date=date(2026, 11, 2),
        created_by=admin.id,
        unit_cost_base=Decimal("0.200000"),
        batch_number="SPICE-EARLY-EXP",
        expiry_date=date(2026, 12, 15),
    )
    # Issue 1000 g -> FEFO must consume SPICE-EARLY-EXP (2026-12-15) completely before SPICE-LATE-EXP (2027-12-31)
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=refs["spice_id"],
        quantity_delta_base=Decimal("-1000"),
        movement_type="PRODUCTION_ISSUE",
        source_document_type="PRODUCTION_RUN",
        source_document_id=901,
        transaction_date=date(2026, 11, 2),
        created_by=prod_user.id,
    )
    early = db.query(StockBatch).filter_by(batch_number="SPICE-EARLY-EXP").first()
    late = db.query(StockBatch).filter_by(batch_number="SPICE-LATE-EXP").first()
    assert early.quantity_remaining == Decimal("0.0000")
    assert late.quantity_remaining == Decimal("1000.0000")

    # Stock adjustment maker-checker approval
    flour_before = get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"])
    adj = create_stock_adjustment(
        db,
        item_category="RAW_MATERIAL",
        item_id=refs["flour_id"],
        quantity_delta_base=Decimal("-2000"),
        reason="Moisture loss audit",
        adjustment_date=date(2026, 11, 2),
        user_id=prod_user.id,
        require_approval=True,
    )
    assert adj.status == "PENDING"
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"]) == flour_before

    approve_stock_adjustment(db, adj.id, user_id=admin.id)
    assert adj.status == "APPROVED"
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"]) == flour_before - Decimal("2000.0000")

    # Due-date ageing verification (Retailer A has credit_terms_days=30; invoice on Nov 2 -> due Dec 2)
    ord_age = create_order(
        db,
        customer_id=refs["retailer_a_id"],
        salesman_id=salesman_a.id,
        order_date=date(2026, 11, 2),
        items=[{"product_id": refs["product_id"], "quantity": Decimal("10"), "unit_code": "packet"}],
        notes=None,
        idempotency_key="age-ord",
        submit_immediately=True,
        actor=salesman_a,
    )
    approve_order(db, ord_age.id, actor=admin)
    inv_age = create_invoice_from_order(db, order_id=ord_age.id, invoice_date=date(2026, 11, 2), user_id=admin.id)
    # 45 days after due_date (2026-12-02 + 45d = 2027-01-16) -> must land in 31-60 bucket!
    ageing = get_customer_receivables_and_ageing(db, as_of_date=inv_age.due_date + timedelta(days=45))
    ret_a = next(a for a in ageing if a["customer_id"] == refs["retailer_a_id"])
    assert ret_a["bucket_31_60"] == Decimal("525.00")


def test_alembic_migrations_upgrade_and_downgrade(tmp_path):
    db_file = tmp_path / "mig_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"

    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    up = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
    )
    assert up.returncode == 0, f"alembic upgrade failed: {up.stderr}\n{up.stdout}"

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
    )
    assert down.returncode == 0, f"alembic downgrade failed: {down.stderr}\n{down.stdout}"
