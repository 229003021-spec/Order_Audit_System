from datetime import date
from decimal import Decimal
import pytest

from app.core.exceptions import DuplicateRequestError, InsufficientStockError
from app.services.inventory_service import get_current_stock_base
from app.services.production_service import add_production_expense, create_production_run
from app.services.purchase_service import create_purchase


def test_production_stock_variances_damaged_pkg_and_costing(seeded_base):
    db, refs = seeded_base

    # Purchase 60 kg flour @ ₹45/kg first
    create_purchase(
        db,
        supplier_id=refs["supplier_id"],
        purchase_date=date(2026, 11, 2),
        reference_number="PO-B1",
        notes=None,
        items=[{"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "quantity": Decimal("60"), "unit_code": "kg", "unit_rate": Decimal("45.00")}],
        user_id=refs["users"]["admin"],
        post_immediately=True,
    )

    run = create_production_run(
        db,
        product_id=refs["product_id"],
        bom_id=refs["bom_id"],
        batch_multiplier=Decimal("1"),
        production_date=date(2026, 11, 2),
        actual_good_output_qty=Decimal("188"),
        scrap_wastage_qty=Decimal("12"),
        supervisor_id=refs["users"]["production"],
        notes="Batch test",
        material_consumptions=[
            {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "actual_qty": Decimal("40"), "unit_code": "kg"},
            {"item_category": "RAW_MATERIAL", "item_id": refs["oil_id"], "actual_qty": Decimal("10.5"), "unit_code": "litre"},
            {"item_category": "RAW_MATERIAL", "item_id": refs["spice_id"], "actual_qty": Decimal("1.2"), "unit_code": "kg"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": refs["pouch_id"], "actual_qty": Decimal("188"), "damaged_qty": Decimal("6"), "unit_code": "piece"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": refs["carton_id"], "actual_qty": Decimal("9"), "unit_code": "piece"},
        ],
        user_id=refs["users"]["production"],
        idempotency_key="prod-key-1",
        post_immediately=True,
    )
    add_production_expense(db, run_id=run.id, expense_type="LABOUR", description="Labour", amount=Decimal("1200"), expense_date=date(2026, 11, 2), user_id=refs["users"]["production"])
    add_production_expense(db, run_id=run.id, expense_type="GAS_POWER", description="Gas/Power", amount=Decimal("600"), expense_date=date(2026, 11, 2), user_id=refs["users"]["production"])
    db.commit()

    # Stock assertions
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"]) == Decimal("120000.0000")
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["oil_id"]) == Decimal("19500.0000")
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["spice_id"]) == Decimal("3800.0000")
    assert get_current_stock_base(db, "PACKAGING_MATERIAL", refs["pouch_id"]) == Decimal("306.0000")
    assert get_current_stock_base(db, "PACKAGING_MATERIAL", refs["carton_id"]) == Decimal("21.0000")
    assert get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"]) == Decimal("238.0000")

    # Variance assertions
    assert run.yield_variance_pct == Decimal("-6.00")
    assert run.has_variance_alert is True
    oil_issue = next(i for i in run.material_issues if i.item_id == refs["oil_id"] and i.item_category == "RAW_MATERIAL")
    assert oil_issue.variance_pct == Decimal("5.00")
    assert oil_issue.exceeds_tolerance is True

    # Costing assertions
    assert run.raw_material_cost == Decimal("3435.00")  # 1725 + 1470 + 240
    assert run.packaging_cost == Decimal("620.00")      # 485 + 135
    assert run.labour_cost == Decimal("1200.00")
    assert run.overhead_cost == Decimal("600.00")
    assert run.total_production_cost == Decimal("5855.00")
    assert round(run.cost_per_good_unit, 2) == Decimal("31.14")

    # Duplicate idempotency key prevention
    with pytest.raises(DuplicateRequestError):
        create_production_run(
            db,
            product_id=refs["product_id"],
            bom_id=refs["bom_id"],
            batch_multiplier=Decimal("1"),
            production_date=date(2026, 11, 2),
            actual_good_output_qty=Decimal("188"),
            scrap_wastage_qty=Decimal("0"),
            supervisor_id=refs["users"]["production"],
            notes=None,
            material_consumptions=[],
            idempotency_key="prod-key-1",
            user_id=refs["users"]["production"],
        )


def test_production_rollback_on_mid_transaction_failure(seeded_base):
    db, refs = seeded_base
    flour_before = get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"])
    fg_before = get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"])

    # Force failure on cartons (requesting 999 cartons when only 30 exist) AFTER flour/oil/spice are processed
    with pytest.raises(InsufficientStockError):
        try:
            create_production_run(
                db,
                product_id=refs["product_id"],
                bom_id=refs["bom_id"],
                batch_multiplier=Decimal("1"),
                production_date=date(2026, 11, 2),
                actual_good_output_qty=Decimal("200"),
                scrap_wastage_qty=Decimal("0"),
                supervisor_id=refs["users"]["production"],
                notes=None,
                material_consumptions=[
                    {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "actual_qty": Decimal("40"), "unit_code": "kg"},
                    {"item_category": "PACKAGING_MATERIAL", "item_id": refs["carton_id"], "actual_qty": Decimal("999"), "unit_code": "piece"},
                ],
                user_id=refs["users"]["production"],
                post_immediately=True,
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

    # Verify flour and FG stocks are completely untouched after rollback
    assert get_current_stock_base(db, "RAW_MATERIAL", refs["flour_id"]) == flour_before
    assert get_current_stock_base(db, "FINISHED_GOOD", refs["product_id"]) == fg_before


def test_packaging_purchase_and_production_run_api_expenses_wastage(client, seeded_base):
    from tests.conftest import login_token

    db, refs = seeded_base
    admin_hdrs = login_token(client, "admin")
    prod_hdrs = login_token(client, "production")

    # 1. Record packaging material purchase via API
    po_resp = client.post(
        "/api/v1/purchases",
        headers=admin_hdrs,
        json={
            "supplier_id": refs["supplier_id"],
            "purchase_date": "2026-11-02",
            "reference_number": "PKG-INV-1",
            "post_immediately": True,
            "items": [
                {
                    "item_category": "PACKAGING_MATERIAL",
                    "item_id": refs["pouch_id"],
                    "quantity": "100",
                    "unit_code": "piece",
                    "unit_rate": "3.00",
                }
            ],
        },
    )
    assert po_resp.status_code == 201, po_resp.text
    assert get_current_stock_base(db, "PACKAGING_MATERIAL", refs["pouch_id"]) == Decimal("600.0000")

    # 2. Submit production run via API with explicit bom_id, inline expenses, and scrap wastage
    run_payload = {
        "product_id": refs["product_id"],
        "bom_id": refs["bom_id"],
        "batch_multiplier": "1",
        "production_date": "2026-11-02",
        "actual_good_output_qty": "190",
        "scrap_wastage_qty": "10",
        "idempotency_key": "api-run-retry-1",
        "material_consumptions": [
            {"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "actual_qty": "40", "unit_code": "kg"},
            {"item_category": "RAW_MATERIAL", "item_id": refs["oil_id"], "actual_qty": "10", "unit_code": "litre"},
            {"item_category": "RAW_MATERIAL", "item_id": refs["spice_id"], "actual_qty": "1.2", "unit_code": "kg"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": refs["pouch_id"], "actual_qty": "190", "damaged_qty": "2", "unit_code": "piece"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": refs["carton_id"], "actual_qty": "10", "unit_code": "piece"},
        ],
        "expenses": [
            {"expense_type": "LABOUR", "description": "Shift Labour", "amount": "1200"},
            {"expense_type": "GAS_POWER", "description": "Gas & Electricity", "amount": "600"},
        ],
        "post_immediately": True,
    }
    run_resp = client.post("/api/v1/production/runs", headers=prod_hdrs, json=run_payload)
    assert run_resp.status_code == 201, run_resp.text
    run_data = run_resp.json()
    assert run_data["wastage_pct"] == "5.00"
    assert run_data["labour_cost"] == "1200.00"
    assert run_data["overhead_cost"] == "600.00"

    # 3. Retrying with same idempotency_key is rejected without double-deduction
    retry_resp = client.post("/api/v1/production/runs", headers=prod_hdrs, json=run_payload)
    assert retry_resp.status_code == 409
