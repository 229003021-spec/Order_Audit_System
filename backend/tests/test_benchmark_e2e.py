from decimal import Decimal
from tests.conftest import login_token
from app.seeds.benchmark_seed import seed_benchmark_data


ALL_16_REPORTS = [
    "sales_register",
    "customer_wise_sales",
    "product_wise_sales",
    "gst_outward_summary",
    "purchase_register",
    "raw_material_stock",
    "packaging_stock",
    "finished_goods_stock",
    "stock_ledger",
    "production_report",
    "planned_vs_actual_consumption",
    "yield_and_wastage",
    "production_costing",
    "payments_collections",
    "outstanding_receivables",
    "customer_ageing",
]


def test_full_end_to_end_benchmark_and_exports(client, db_session):
    refs = seed_benchmark_data(db_session, run_operations=True)
    auditor_hdrs = login_token(client, "auditor")
    admin_hdrs = login_token(client, "admin")
    owner_hdrs = login_token(client, "owner")

    # 1. Verify inventory summary matches exact benchmark numbers & reconciles with ledger
    inv_summary = client.get("/api/v1/inventory/summary", headers=auditor_hdrs).json()
    by_name = {row["item_name"]: row for row in inv_summary}

    assert Decimal(by_name["Flour"]["display_quantity"]) == Decimal("120.0000")
    assert Decimal(by_name["Flour"]["display_avg_unit_cost"]) == Decimal("43.125000")
    assert by_name["Flour"]["is_reconciled"] is True

    assert Decimal(by_name["Cooking oil"]["display_quantity"]) == Decimal("19.5000")
    assert by_name["Cooking oil"]["is_reconciled"] is True

    assert Decimal(by_name["Spice mix"]["display_quantity"]) == Decimal("3.8000")
    assert by_name["Spice mix"]["is_reconciled"] is True

    assert Decimal(by_name["200 g pouch"]["display_quantity"]) == Decimal("306.0000")
    assert by_name["200 g pouch"]["is_reconciled"] is True

    assert Decimal(by_name["Carton"]["display_quantity"]) == Decimal("21.0000")
    assert by_name["Carton"]["is_reconciled"] is True

    assert Decimal(by_name["Murukku 200 g"]["display_quantity"]) == Decimal("88.0000")
    assert by_name["Murukku 200 g"]["is_reconciled"] is True

    # 2. Verify production run variances & costing
    costing = client.get("/api/v1/production/costing", headers=auditor_hdrs).json()
    assert len(costing) == 1
    c = costing[0]
    assert Decimal(c["raw_material_cost"]) == Decimal("3435.00")
    assert Decimal(c["packaging_cost"]) == Decimal("620.00")
    assert Decimal(c["material_and_packaging_cost"]) == Decimal("4055.00")
    assert Decimal(c["labour_cost"]) == Decimal("1200.00")
    assert Decimal(c["gas_power_cost"]) == Decimal("600.00")
    assert Decimal(c["total_production_cost"]) == Decimal("5855.00")
    assert Decimal(c["good_output_qty"]) == Decimal("188.0000")
    assert Decimal(c["cost_per_packet"]) == Decimal("31.14")

    # 3. Verify Retailer A invoice & outstanding
    invoices = client.get("/api/v1/invoices", headers=auditor_hdrs).json()
    assert len(invoices) == 1
    inv_a = invoices[0]
    assert Decimal(inv_a["taxable_value"]) == Decimal("7500.00")
    assert Decimal(inv_a["cgst_amount"]) == Decimal("187.50")
    assert Decimal(inv_a["sgst_amount"]) == Decimal("187.50")
    assert Decimal(inv_a["igst_amount"]) == Decimal("0.00")
    assert Decimal(inv_a["total_amount"]) == Decimal("7875.00")
    assert Decimal(inv_a["paid_amount"]) == Decimal("4000.00")
    assert Decimal(inv_a["outstanding_amount"]) == Decimal("3875.00")

    # PDF invoice generation
    pdf_resp = client.get(f"/api/v1/invoices/{inv_a['id']}/pdf", headers=auditor_hdrs)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content[:4] == b"%PDF"

    # 4. Verify Distributor B order shows shortage of 32 packets and approval fails
    order_b = client.get(f"/api/v1/orders/{refs['order_b_id']}", headers=admin_hdrs).json()
    assert order_b["has_stock_shortage"] is True
    avail = order_b["stock_availability"][0]
    assert Decimal(avail["requested_qty"]) == Decimal("120.0000")
    assert Decimal(avail["available_qty"]) == Decimal("88.0000")
    assert Decimal(avail["shortage_qty"]) == Decimal("32.0000")

    approve_b = client.post(f"/api/v1/orders/{refs['order_b_id']}/approve", headers=admin_hdrs)
    assert approve_b.status_code == 409

    # 5. Verify all 16 reports + CSV, XLSX, PDF exports
    for key in ALL_16_REPORTS:
        r_resp = client.get(f"/api/v1/reports/{key}?start_date=2026-11-01&end_date=2026-11-30", headers=auditor_hdrs)
        assert r_resp.status_code == 200, f"Report {key} failed: {r_resp.text}"
        assert len(r_resp.json()["rows"]) >= 1, f"Report {key} returned 0 rows"

    csv_resp = client.get("/api/v1/reports/sales_register/export?format=csv", headers=auditor_hdrs)
    assert csv_resp.status_code == 200
    assert b"FF/2026-27/0001" in csv_resp.content

    xlsx_resp = client.get("/api/v1/reports/production_costing/export?format=xlsx", headers=auditor_hdrs)
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"  # ZIP/XLSX signature

    pdf_rep = client.get("/api/v1/reports/gst_outward_summary/export?format=pdf", headers=auditor_hdrs)
    assert pdf_rep.status_code == 200
    assert pdf_rep.content[:4] == b"%PDF"

    # 6. Verify Owner Dashboard metrics
    dash = client.get("/api/v1/dashboard/owner?start_date=2026-11-01&end_date=2026-11-02", headers=owner_hdrs).json()
    assert Decimal(dash["todays_sales"]) == Decimal("7875.00")
    assert Decimal(dash["customer_outstanding_balance"]) == Decimal("3875.00")
    assert len(dash["variance_alerts"]) == 1
