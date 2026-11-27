"""
Deterministic benchmark seed script for FactoryFlow ERP.
Populates the exact food-manufacturing scenario (Murukku 200 g) and all 5 demo role accounts.
"""
from datetime import date
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Base,
    BOM,
    BOMItem,
    BusinessSetting,
    Customer,
    GstRate,
    PackagingMaterial,
    PriceList,
    Product,
    ProductCategory,
    RawMaterial,
    Role,
    Supplier,
    Unit,
    User,
)
from app.services.bom_service import create_bom
from app.services.dispatch_service import create_dispatch
from app.services.inventory_service import record_stock_movement
from app.services.invoice_service import create_invoice_from_order
from app.services.order_service import approve_order, create_order
from app.services.payment_service import record_payment
from app.services.production_service import add_production_expense, create_production_run
from app.services.purchase_service import create_purchase

BENCHMARK_DATE = date(2026, 11, 2)

DEMO_USERS = [
    ("salesman_a", "salesman_a@factoryflow.in", "Salesman A (Karthik)", "SALESMAN", "Demo@123"),
    ("salesman_b", "salesman_b@factoryflow.in", "Salesman B (Priya)", "SALESMAN", "Demo@123"),
    ("admin", "admin@factoryflow.in", "Factory Admin (Meera)", "ADMIN", "Demo@123"),
    ("production", "production@factoryflow.in", "Production Lead (Rajan)", "PRODUCTION", "Demo@123"),
    ("auditor", "auditor@factoryflow.in", "Internal Auditor (Suresh)", "AUDITOR", "Demo@123"),
    ("owner", "owner@factoryflow.in", "Managing Director (Arvind)", "OWNER", "Demo@123"),
]


def reset_database(db: Session) -> None:
    bind = db.get_bind()
    db.close()
    Base.metadata.drop_all(bind=bind)
    Base.metadata.create_all(bind=bind)


def seed_benchmark_data(db: Session, *, run_operations: bool = True) -> dict:
    """Seed masters, opening stock, and optionally run all 8 benchmark operations."""
    # 1. Roles & Demo Users
    role_map: dict[str, Role] = {}
    for role_name, desc in [
        ("SALESMAN", "Field sales order entry for assigned customers"),
        ("ADMIN", "Customer, product, purchase, order approval, invoice, dispatch & payment admin"),
        ("PRODUCTION", "BOM view, production runs, consumption, wastage and production reporting"),
        ("AUDITOR", "Read-only audit access and report exports"),
        ("OWNER", "Executive dashboard, financial metrics and business settings"),
    ]:
        role = Role(name=role_name, description=desc)
        db.add(role)
        db.flush()
        role_map[role_name] = role

    user_map: dict[str, User] = {}
    for username, email, full_name, role_name, password in DEMO_USERS:
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role_id=role_map[role_name].id,
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_map[username] = user

    # 2. Business Settings (Factory in Tamil Nadu, India)
    db.add(
        BusinessSetting(
            company_name="FactoryFlow Foods Pvt. Ltd.",
            gstin="33AABCF1234D1Z5",
            address="Plot 14, SIDCO Industrial Estate, Tiruchirappalli, Tamil Nadu 620015",
            state="Tamil Nadu",
            state_code="33",
            phone="+91-431-2400100",
            email="accounts@factoryflow.in",
            invoice_prefix="FF",
            current_financial_year="2026-27",
            variance_tolerance_pct=Decimal("3.00"),
            allow_backorder=False,
        )
    )

    # 3. Units
    unit_defs = [
        ("g", "Gram", "mass", "g", Decimal("1.000000"), True),
        ("kg", "Kilogram", "mass", "g", Decimal("1000.000000"), False),
        ("ml", "Millilitre", "volume", "ml", Decimal("1.000000"), True),
        ("litre", "Litre", "volume", "ml", Decimal("1000.000000"), False),
        ("piece", "Piece", "count", "piece", Decimal("1.000000"), True),
        ("packet", "Packet", "pack", "packet", Decimal("1.000000"), True),
        ("carton", "Carton", "pack", "packet", Decimal("20.000000"), False),
    ]
    unit_map: dict[str, Unit] = {}
    for code, name, dim, base_code, conv, is_base in unit_defs:
        u = Unit(code=code, name=name, dimension=dim, base_unit_code=base_code, conversion_to_base=conv, is_base=is_base)
        db.add(u)
        db.flush()
        unit_map[code] = u

    # 3b. GST Rate Slabs
    gst_slabs = [
        ("GST 0% (Exempt)", Decimal("0.00"), "1101", "Unbranded / exempt food ingredients"),
        ("GST 5% (Packaged Snacks)", Decimal("5.00"), "21069099", "Packaged South Indian savouries / namkeen"),
        ("GST 12% (Processed Foods)", Decimal("12.00"), "21069099", "Standard processed food slab"),
        ("GST 18% (Services & Packaging)", Decimal("18.00"), "39232100", "Standard packaging & utility services"),
    ]
    gst_map: dict[str, GstRate] = {}
    for g_name, g_rate, g_hsn, g_desc in gst_slabs:
        half = (g_rate / Decimal("2")).quantize(Decimal("0.01"))
        g = GstRate(
            name=g_name,
            rate_percent=g_rate,
            cgst_percent=half,
            sgst_percent=g_rate - half,
            igst_percent=g_rate,
            hsn_code=g_hsn,
            description=g_desc,
            created_by=user_map["admin"].id,
        )
        db.add(g)
        db.flush()
        gst_map[str(g_rate)] = g

    # 4. Product Category & Product: Murukku 200 g
    cat_savouries = ProductCategory(name="Traditional Savouries", description="South Indian crispy snacks")
    db.add(cat_savouries)
    db.flush()

    murukku = Product(
        name="Murukku 200 g",
        sku="FG-MRK-200G",
        category_id=cat_savouries.id,
        gst_rate_id=gst_map["5.00"].id,
        pack_size_label="200 g",
        pack_weight_grams=Decimal("200.000"),
        packets_per_carton=20,
        selling_price=Decimal("50.00"),
        gst_rate=Decimal("5.00"),
        hsn_code="21069099",
        unit_id=unit_map["packet"].id,
        reorder_level=Decimal("100.0000"),
        created_by=user_map["admin"].id,
    )
    db.add(murukku)
    db.flush()

    # Price list entries (₹50 before tax)
    db.add(PriceList(name="Retail Standard", product_id=murukku.id, customer_type="RETAILER", unit_price=Decimal("50.00")))
    db.add(PriceList(name="Distributor Standard", product_id=murukku.id, customer_type="DISTRIBUTOR", unit_price=Decimal("50.00")))

    # 5. Raw Materials & Packaging Materials
    flour = RawMaterial(
        name="Flour",
        sku="RM-FLOUR",
        base_unit_id=unit_map["g"].id,
        display_unit_code="kg",
        reorder_level_base=Decimal("50000.0000"),
        valuation_method="WEIGHTED_AVERAGE",
        created_by=user_map["admin"].id,
    )
    oil = RawMaterial(
        name="Cooking oil",
        sku="RM-OIL",
        base_unit_id=unit_map["ml"].id,
        display_unit_code="litre",
        reorder_level_base=Decimal("15000.0000"),
        valuation_method="WEIGHTED_AVERAGE",
        created_by=user_map["admin"].id,
    )
    spice = RawMaterial(
        name="Spice mix",
        sku="RM-SPICE",
        base_unit_id=unit_map["g"].id,
        display_unit_code="kg",
        reorder_level_base=Decimal("2000.0000"),
        valuation_method="WEIGHTED_AVERAGE",
        created_by=user_map["admin"].id,
    )
    pouch = PackagingMaterial(
        name="200 g pouch",
        sku="PKG-POUCH-200G",
        base_unit_id=unit_map["piece"].id,
        default_purchase_rate=Decimal("2.5000"),
        reorder_level_base=Decimal("250.0000"),
        created_by=user_map["admin"].id,
    )
    carton = PackagingMaterial(
        name="Carton",
        sku="PKG-CARTON",
        base_unit_id=unit_map["piece"].id,
        default_purchase_rate=Decimal("15.0000"),
        reorder_level_base=Decimal("15.0000"),
        created_by=user_map["admin"].id,
    )
    db.add_all([flour, oil, spice, pouch, carton])
    db.flush()

    # 6. Suppliers & Customers
    supplier = Supplier(
        name="Cauvery Agro Mills",
        gstin="33AAACC4455K1Z2",
        address="42 Market Road, Thanjavur, Tamil Nadu 613001",
        state="Tamil Nadu",
        state_code="33",
        contact_name="Senthil Kumar",
        phone="+91-98422-11001",
        email="sales@cauveryagro.in",
        created_by=user_map["admin"].id,
    )
    retailer_a = Customer(
        name="Retailer A",
        customer_type="RETAILER",
        gstin="33AAACR1122M1Z9",
        billing_address="18 Big Bazaar Street, Tiruchirappalli, Tamil Nadu 620008",
        state="Tamil Nadu",
        state_code="33",
        contact_name="Murugan",
        phone="+91-98421-33445",
        email="retailer.a@example.in",
        assigned_salesman_id=user_map["salesman_a"].id,
        credit_terms_days=30,
        created_by=user_map["admin"].id,
    )
    distributor_b = Customer(
        name="Distributor B",
        customer_type="DISTRIBUTOR",
        gstin="29AAACD9988N1Z4",
        billing_address="77 Industrial Suburb, Yeshwanthpur, Bengaluru, Karnataka 560022",
        state="Karnataka",
        state_code="29",
        contact_name="Raghavendra",
        phone="+91-98450-77889",
        email="distributor.b@example.in",
        assigned_salesman_id=user_map["salesman_b"].id,
        credit_terms_days=30,
        created_by=user_map["admin"].id,
    )
    db.add_all([supplier, retailer_a, distributor_b])
    db.flush()

    # 7. BOM v1 for Murukku 200 g
    bom = create_bom(
        db,
        product_id=murukku.id,
        version="v1.0",
        batch_size_label="1 Batch (200 packets)",
        expected_output_qty=Decimal("200"),
        expected_output_unit_code="packet",
        effective_date=date(2026, 11, 1),
        is_active=True,
        notes="Standard Murukku 200 g recipe",
        items=[
            {"item_category": "RAW_MATERIAL", "item_id": flour.id, "standard_quantity": Decimal("40"), "unit_code": "kg"},
            {"item_category": "RAW_MATERIAL", "item_id": oil.id, "standard_quantity": Decimal("10"), "unit_code": "litre"},
            {"item_category": "RAW_MATERIAL", "item_id": spice.id, "standard_quantity": Decimal("1.2"), "unit_code": "kg"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": pouch.id, "standard_quantity": Decimal("200"), "unit_code": "piece"},
            {"item_category": "PACKAGING_MATERIAL", "item_id": carton.id, "standard_quantity": Decimal("10"), "unit_code": "piece"},
        ],
        user_id=user_map["admin"].id,
    )

    # 8. Opening Stock (2026-11-01)
    open_date = date(2026, 11, 1)
    # Flour: 100 kg = 100,000 g @ ₹42/kg = 0.042 ₹/g
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=flour.id,
        quantity_delta_base=Decimal("100000"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=1,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("0.042000"),
        reference_number="OPEN-2026-11",
        notes="Opening Flour: 100 kg @ INR 42/kg",
    )
    # Cooking oil: 30 litres = 30,000 ml @ ₹140/litre = 0.140 ₹/ml
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=oil.id,
        quantity_delta_base=Decimal("30000"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=2,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("0.140000"),
        reference_number="OPEN-2026-11",
        notes="Opening Oil: 30 litres @ INR 140/litre",
    )
    # Spice mix: 5 kg = 5,000 g @ ₹200/kg = 0.200 ₹/g
    record_stock_movement(
        db,
        item_category="RAW_MATERIAL",
        item_id=spice.id,
        quantity_delta_base=Decimal("5000"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=3,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("0.200000"),
        reference_number="OPEN-2026-11",
        notes="Opening Spice mix: 5 kg @ INR 200/kg",
    )
    # 200 g pouches: 500 pieces @ ₹2.50/piece
    record_stock_movement(
        db,
        item_category="PACKAGING_MATERIAL",
        item_id=pouch.id,
        quantity_delta_base=Decimal("500"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=4,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("2.500000"),
        reference_number="OPEN-2026-11",
        notes="Opening 200 g pouches: 500 pieces @ INR 2.50",
    )
    # Cartons: 30 pieces @ ₹15/piece
    record_stock_movement(
        db,
        item_category="PACKAGING_MATERIAL",
        item_id=carton.id,
        quantity_delta_base=Decimal("30"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=5,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("15.000000"),
        reference_number="OPEN-2026-11",
        notes="Opening Cartons: 30 pieces @ INR 15",
    )
    # Finished Murukku 200 g: 50 packets
    record_stock_movement(
        db,
        item_category="FINISHED_GOOD",
        item_id=murukku.id,
        quantity_delta_base=Decimal("50"),
        movement_type="OPENING_STOCK",
        source_document_type="OPENING_BALANCE",
        source_document_id=6,
        transaction_date=open_date,
        created_by=user_map["admin"].id,
        unit_cost_base=Decimal("30.000000"),
        reference_number="OPEN-2026-11",
        notes="Opening Finished Murukku 200 g: 50 packets",
    )

    result_refs: dict = {
        "users": {k: v.id for k, v in user_map.items()},
        "product_id": murukku.id,
        "bom_id": bom.id,
        "flour_id": flour.id,
        "oil_id": oil.id,
        "spice_id": spice.id,
        "pouch_id": pouch.id,
        "carton_id": carton.id,
        "supplier_id": supplier.id,
        "retailer_a_id": retailer_a.id,
        "distributor_b_id": distributor_b.id,
    }

    if run_operations:
        # Op 1: Purchase 60 kg flour at ₹45/kg
        purchase = create_purchase(
            db,
            supplier_id=supplier.id,
            purchase_date=BENCHMARK_DATE,
            reference_number="SUP-INV-101",
            notes="Benchmark flour purchase 60 kg @ INR 45/kg",
            items=[
                {
                    "item_category": "RAW_MATERIAL",
                    "item_id": flour.id,
                    "quantity": Decimal("60"),
                    "unit_code": "kg",
                    "unit_rate": Decimal("45.00"),
                }
            ],
            user_id=user_map["admin"].id,
            post_immediately=True,
        )

        # Op 2 & Op 8: Production run + Labour ₹1,200 + Gas/power ₹600
        run = create_production_run(
            db,
            product_id=murukku.id,
            bom_id=bom.id,
            batch_multiplier=Decimal("1"),
            production_date=BENCHMARK_DATE,
            actual_good_output_qty=Decimal("188"),
            scrap_wastage_qty=Decimal("12"),
            supervisor_id=user_map["production"].id,
            notes="Benchmark production batch #1",
            material_consumptions=[
                {"item_category": "RAW_MATERIAL", "item_id": flour.id, "actual_qty": Decimal("40"), "unit_code": "kg"},
                {"item_category": "RAW_MATERIAL", "item_id": oil.id, "actual_qty": Decimal("10.5"), "unit_code": "litre"},
                {"item_category": "RAW_MATERIAL", "item_id": spice.id, "actual_qty": Decimal("1.2"), "unit_code": "kg"},
                {
                    "item_category": "PACKAGING_MATERIAL",
                    "item_id": pouch.id,
                    "actual_qty": Decimal("188"),
                    "damaged_qty": Decimal("6"),
                    "unit_code": "piece",
                },
                {"item_category": "PACKAGING_MATERIAL", "item_id": carton.id, "actual_qty": Decimal("9"), "unit_code": "piece"},
            ],
            user_id=user_map["production"].id,
            post_immediately=True,
        )
        add_production_expense(
            db,
            run_id=run.id,
            expense_type="LABOUR",
            description="Batch shift labour charges",
            amount=Decimal("1200.00"),
            expense_date=BENCHMARK_DATE,
            user_id=user_map["production"].id,
        )
        add_production_expense(
            db,
            run_id=run.id,
            expense_type="GAS_POWER",
            description="LPG & fryer electricity",
            amount=Decimal("600.00"),
            expense_date=BENCHMARK_DATE,
            user_id=user_map["production"].id,
        )

        # Op 3 & Op 4: Salesman A order -> Retailer A (150 packets) -> Approve -> Invoice -> Dispatch
        order_a = create_order(
            db,
            customer_id=retailer_a.id,
            salesman_id=user_map["salesman_a"].id,
            order_date=BENCHMARK_DATE,
            items=[{"product_id": murukku.id, "quantity": Decimal("150"), "unit_code": "packet"}],
            notes="Retailer A monthly stock order",
            idempotency_key="bench-order-retailer-a",
            submit_immediately=True,
            actor=user_map["salesman_a"],
        )
        approve_order(db, order_a.id, actor=user_map["admin"])
        invoice_a = create_invoice_from_order(
            db,
            order_id=order_a.id,
            invoice_date=BENCHMARK_DATE,
            user_id=user_map["admin"].id,
        )
        dispatch_a = create_dispatch(
            db,
            invoice_id=invoice_a.id,
            dispatch_date=BENCHMARK_DATE,
            reference_number="LR-TN-2026-001",
            notes="Dispatched 150 packets to Retailer A",
            items=None,
            user_id=user_map["admin"].id,
        )

        # Op 5 & Op 6: Salesman B order -> Distributor B (120 packets) - left SUBMITTED showing shortage 32
        order_b = create_order(
            db,
            customer_id=distributor_b.id,
            salesman_id=user_map["salesman_b"].id,
            order_date=BENCHMARK_DATE,
            items=[{"product_id": murukku.id, "quantity": Decimal("120"), "unit_code": "packet"}],
            notes="Distributor B Karnataka order (shortage demo)",
            idempotency_key="bench-order-distributor-b",
            submit_immediately=True,
            actor=user_map["salesman_b"],
        )

        # Op 7: Record ₹4,000 payment from Retailer A
        payment_a = record_payment(
            db,
            customer_id=retailer_a.id,
            payment_date=BENCHMARK_DATE,
            amount=Decimal("4000.00"),
            payment_method="NEFT",
            transaction_reference="UTR2611020091",
            notes="Part payment against Retailer A invoice",
            allocations=[{"invoice_id": invoice_a.id, "amount": Decimal("4000.00")}],
            user_id=user_map["admin"].id,
        )

        result_refs.update(
            {
                "purchase_id": purchase.id,
                "production_run_id": run.id,
                "order_a_id": order_a.id,
                "invoice_a_id": invoice_a.id,
                "dispatch_a_id": dispatch_a.id,
                "order_b_id": order_b.id,
                "payment_a_id": payment_a.id,
            }
        )

    db.commit()
    return result_refs


def main() -> None:
    import argparse
    import os
    import sys

    parser = argparse.ArgumentParser(description="FactoryFlow Benchmark Seed Tool")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="WARNING: Drop all tables and destroy existing data before seeding.",
    )
    parser.add_argument(
        "--confirm-destroy-demo-data",
        action="store_true",
        help="Required explicit confirmation when --reset is used.",
    )
    args = parser.parse_args()

    app_env = os.environ.get("APP_ENV", "development").lower()
    allow_reset = os.environ.get("ALLOW_DEMO_RESET", "false").lower() == "true"

    db = SessionLocal()
    try:
        if args.reset:
            if app_env == "production" and not allow_reset:
                print("ERROR: --reset is blocked when APP_ENV=production unless ALLOW_DEMO_RESET=true.", file=sys.stderr)
                sys.exit(1)
            if not args.confirm_destroy_demo_data:
                print("WARNING: --reset destroys all database records! Pass --confirm-destroy-demo-data to proceed.", file=sys.stderr)
                sys.exit(1)
            print("WARNING: Destroying existing database records and re-seeding benchmark data...")
            reset_database(db)
            db = SessionLocal()
            refs = seed_benchmark_data(db, run_operations=True)
            print("FactoryFlow benchmark reset & seed completed:", refs)
        else:
            existing_user = db.query(User).first()
            if existing_user:
                print("Database already contains records; preserving existing data. Use --reset --confirm-destroy-demo-data to wipe and reseed.")
                return
            refs = seed_benchmark_data(db, run_operations=True)
            print("FactoryFlow initial benchmark seed completed:", refs)
    finally:
        db.close()


if __name__ == "__main__":
    main()
