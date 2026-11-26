from datetime import date
from decimal import Decimal
import pytest

from app.core.exceptions import InsufficientStockError
from app.models.inventory import StockBalance
from app.services.inventory_service import get_current_stock_base, get_ledger_sum_base, record_stock_movement
from app.services.purchase_service import create_purchase


def test_purchase_increases_stock_and_weighted_average(seeded_base):
    db, refs = seeded_base
    flour_id = refs["flour_id"]

    # Opening flour = 100 kg = 100000 g @ 0.042/g
    assert get_current_stock_base(db, "RAW_MATERIAL", flour_id) == Decimal("100000.0000")

    create_purchase(
        db,
        supplier_id=refs["supplier_id"],
        purchase_date=date(2026, 11, 2),
        reference_number="PO-TEST-1",
        notes=None,
        items=[
            {
                "item_category": "RAW_MATERIAL",
                "item_id": flour_id,
                "quantity": Decimal("60"),
                "unit_code": "kg",
                "unit_rate": Decimal("45.00"),
            }
        ],
        user_id=refs["users"]["admin"],
        post_immediately=True,
    )
    db.commit()

    # 100 + 60 = 160 kg = 160000 g
    assert get_current_stock_base(db, "RAW_MATERIAL", flour_id) == Decimal("160000.0000")
    assert get_ledger_sum_base(db, "RAW_MATERIAL", flour_id) == Decimal("160000.0000")

    bal = db.query(StockBalance).filter_by(item_category="RAW_MATERIAL", item_id=flour_id).first()
    # Weighted avg: ((100*42) + (60*45)) / 160 = 43.125/kg = 0.043125/g
    assert bal.avg_unit_cost_base == Decimal("0.043125")
    assert bal.total_inventory_value == Decimal("6900.00")


def test_insufficient_stock_rejection(seeded_base):
    db, refs = seeded_base
    with pytest.raises(InsufficientStockError):
        record_stock_movement(
            db,
            item_category="FINISHED_GOOD",
            item_id=refs["product_id"],
            quantity_delta_base=Decimal("-51"),
            movement_type="SALES_DISPATCH",
            source_document_type="DISPATCH",
            source_document_id=999,
            transaction_date=date(2026, 11, 2),
            created_by=refs["users"]["admin"],
        )
