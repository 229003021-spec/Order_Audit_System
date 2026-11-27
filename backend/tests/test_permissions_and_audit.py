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


def test_user_management_crud_rbac_and_logout_audit(client, seeded_base):
    salesman_hdrs = login_token(client, "salesman_a")
    prod_hdrs = login_token(client, "production")
    auditor_hdrs = login_token(client, "auditor")
    admin_hdrs = login_token(client, "admin")
    owner_hdrs = login_token(client, "owner")

    # 1. Roles endpoint only available to ADMIN and OWNER
    assert client.get("/api/v1/auth/roles", headers=salesman_hdrs).status_code == 403
    assert client.get("/api/v1/auth/roles", headers=auditor_hdrs).status_code == 403
    roles_resp = client.get("/api/v1/auth/roles", headers=admin_hdrs)
    assert roles_resp.status_code == 200
    assert len(roles_resp.json()) == 5

    # 2. Non-admin roles cannot create or update users (AUDITOR is read-only)
    create_payload = {
        "username": "salesman_c",
        "email": "salesman_c@factoryflow.in",
        "full_name": "Salesman C",
        "password": "Password@123",
        "role_name": "SALESMAN",
        "is_active": True,
    }
    for hdrs in (salesman_hdrs, prod_hdrs, auditor_hdrs):
        assert client.post("/api/v1/auth/users", headers=hdrs, json=create_payload).status_code == 403

    # 3. ADMIN cannot create an OWNER account, but can create SALESMAN
    owner_create = {**create_payload, "username": "new_owner", "email": "new_owner@factoryflow.in", "role_name": "OWNER"}
    assert client.post("/api/v1/auth/users", headers=admin_hdrs, json=owner_create).status_code == 403

    created_resp = client.post("/api/v1/auth/users", headers=admin_hdrs, json=create_payload)
    assert created_resp.status_code == 201, created_resp.text
    created_user = created_resp.json()
    assert created_user["username"] == "salesman_c"
    assert created_user["role_name"] == "SALESMAN"

    # Duplicate username/email rejected
    assert client.post("/api/v1/auth/users", headers=admin_hdrs, json=create_payload).status_code == 409

    # New user can log in (case-insensitive username) and call /me and /logout
    new_hdrs = login_token(client, "Salesman_C", "Password@123")
    assert client.get("/api/v1/auth/me", headers=new_hdrs).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=new_hdrs).status_code == 200

    # 4. ADMIN cannot modify OWNER account, nor deactivate self
    users = client.get("/api/v1/auth/users", headers=admin_hdrs).json()
    owner_row = next(u for u in users if u["role_name"] == "OWNER")
    admin_row = next(u for u in users if u["username"] == "admin")

    assert client.patch(f"/api/v1/auth/users/{owner_row['id']}", headers=admin_hdrs, json={"full_name": "Hack"}).status_code == 403
    assert client.patch(f"/api/v1/auth/users/{admin_row['id']}", headers=admin_hdrs, json={"is_active": False}).status_code == 422

    # 5. OWNER can promote/update, reset password, and deactivate user
    upd_resp = client.patch(
        f"/api/v1/auth/users/{created_user['id']}",
        headers=owner_hdrs,
        json={"full_name": "Salesman C Updated", "role_name": "PRODUCTION", "password": "NewPassword@456"},
    )
    assert upd_resp.status_code == 200, upd_resp.text
    assert upd_resp.json()["role_name"] == "PRODUCTION"

    # Old password fails, new password succeeds
    assert client.post("/api/v1/auth/login", json={"username": "salesman_c", "password": "Password@123"}).status_code == 401
    updated_hdrs = login_token(client, "salesman_c", "NewPassword@456")
    assert client.get("/api/v1/auth/me", headers=updated_hdrs).status_code == 200

    # Deactivating blocks both existing token and new login
    deact_resp = client.patch(
        f"/api/v1/auth/users/{created_user['id']}",
        headers=admin_hdrs,
        json={"is_active": False},
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False
    assert client.get("/api/v1/auth/me", headers=updated_hdrs).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "salesman_c", "password": "NewPassword@456"}).status_code == 401

    # 6. Verify audit trail logged USER_CREATED, USER_UPDATED, USER_LOGOUT without exposing password values
    logs = client.get("/api/v1/audit-logs?entity_type=USER", headers=auditor_hdrs).json()
    user_actions = {l["action"] for l in logs}
    assert {"USER_CREATED", "USER_UPDATED", "USER_LOGOUT"}.issubset(user_actions)
    for entry in logs:
        serialized = str(entry)
        assert "Password@123" not in serialized
        assert "NewPassword@456" not in serialized
        assert "password_hash" not in serialized
