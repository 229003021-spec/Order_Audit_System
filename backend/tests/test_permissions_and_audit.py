from datetime import date
from tests.conftest import login_token
from app.seeds.benchmark_seed import seed_benchmark_data


def test_role_based_permissions_and_audit_logs(client, db_session):
    refs = seed_benchmark_data(db_session, run_operations=True)

    salesman_hdrs = login_token(client, "salesman_a")
    prod_hdrs = login_token(client, "production")
    auditor_hdrs = login_token(client, "auditor")
    admin_hdrs = login_token(client, "admin")
    owner_hdrs = login_token(client, "owner")

    # 1. Salesman cannot approve orders, cannot access BOMs, cannot post stock adjustments
    assert client.post(f"/api/v1/orders/{refs['order_b_id']}/approve", headers=salesman_hdrs).status_code == 403
    assert client.get("/api/v1/boms", headers=salesman_hdrs).status_code == 403
    assert client.post(
        "/api/v1/inventory/adjustments",
        headers=salesman_hdrs,
        json={"item_category": "RAW_MATERIAL", "item_id": refs["flour_id"], "quantity_delta_base": "10", "reason": "hack", "adjustment_date": "2026-11-02"},
    ).status_code == 403

    # 2. Production cannot generate customer invoices
    assert client.post(
        "/api/v1/invoices",
        headers=prod_hdrs,
        json={"order_id": refs["order_a_id"], "invoice_date": "2026-11-02"},
    ).status_code == 403

    # 3. Auditor is strictly read-only: can read reports & audit logs, cannot create/modify transactions
    assert client.get("/api/v1/reports/sales_register", headers=auditor_hdrs).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=auditor_hdrs).status_code == 200
    assert client.post(
        "/api/v1/purchases",
        headers=auditor_hdrs,
        json={"supplier_id": refs["supplier_id"], "purchase_date": "2026-11-02", "items": []},
    ).status_code == 403
    assert client.post(
        "/api/v1/payments",
        headers=auditor_hdrs,
        json={"customer_id": refs["retailer_a_id"], "payment_date": "2026-11-02", "amount": "100"},
    ).status_code == 403

    # 4. Owner can view owner dashboard and update settings; Admin cannot update owner settings
    assert client.get("/api/v1/dashboard/owner", headers=owner_hdrs).status_code == 200
    assert client.patch("/api/v1/settings", headers=admin_hdrs, json={"variance_tolerance_pct": "3.00"}).status_code == 403
    assert client.patch("/api/v1/settings", headers=owner_hdrs, json={"variance_tolerance_pct": "3.00"}).status_code == 200

    # 5. Audit log captured settings update + benchmark actions
    logs = client.get("/api/v1/audit-logs", headers=auditor_hdrs).json()
    actions = {l["action"] for l in logs}
    assert "PURCHASE_POSTED" in actions
    assert "PRODUCTION_POSTED" in actions
    assert "INVOICE_CREATED" in actions
    assert "DISPATCH_POSTED" in actions
    assert "PAYMENT_RECORDED" in actions
    assert "SETTINGS_UPDATED" in actions
