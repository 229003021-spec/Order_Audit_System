from tests.conftest import login_token


def test_gst_rates_master_crud_product_link_and_rbac(client, seeded_base):
    admin_hdrs = login_token(client, "admin")
    auditor_hdrs = login_token(client, "auditor")
    salesman_hdrs = login_token(client, "salesman_a")

    # 1. Seeded GST rates should be listed
    slabs = client.get("/api/v1/masters/gst-rates", headers=auditor_hdrs).json()
    assert len(slabs) >= 4
    slab_5 = next(s for s in slabs if s["rate_percent"] == "5.00")
    assert slab_5["cgst_percent"] == "2.50"
    assert slab_5["sgst_percent"] == "2.50"
    assert slab_5["igst_percent"] == "5.00"

    # 2. Non-admin roles cannot create or update GST slabs
    payload = {"name": "GST 28% (Luxury)", "rate_percent": "28.00", "hsn_code": "21069999"}
    assert client.post("/api/v1/masters/gst-rates", headers=salesman_hdrs, json=payload).status_code == 403
    assert client.post("/api/v1/masters/gst-rates", headers=auditor_hdrs, json=payload).status_code == 403

    # 3. Admin creates a new GST slab & duplicate name is blocked
    created = client.post("/api/v1/masters/gst-rates", headers=admin_hdrs, json=payload)
    assert created.status_code == 201, created.text
    created_data = created.json()
    assert created_data["cgst_percent"] == "14.00"
    assert created_data["sgst_percent"] == "14.00"
    assert created_data["igst_percent"] == "28.00"

    assert client.post("/api/v1/masters/gst-rates", headers=admin_hdrs, json=payload).status_code == 409

    # 4. Product created with gst_rate_id inherits GST rate from the slab
    units = client.get("/api/v1/masters/units", headers=admin_hdrs).json()
    pkt_unit = next(u for u in units if u["code"] == "packet")
    prod_resp = client.post(
        "/api/v1/masters/products",
        headers=admin_hdrs,
        json={
            "name": "Special Mixture 500 g",
            "sku": "FG-MIX-500G",
            "gst_rate_id": created_data["id"],
            "pack_size_label": "500 g",
            "selling_price": "120.00",
            "unit_id": pkt_unit["id"],
        },
    )
    assert prod_resp.status_code == 201, prod_resp.text
    assert prod_resp.json()["gst_rate"] == "28.00"

    # 5. Deactivating a GST slab hides it by default and includes it with include_inactive=true
    upd = client.patch(
        f"/api/v1/masters/gst-rates/{created_data['id']}",
        headers=admin_hdrs,
        json={"is_active": False},
    )
    assert upd.status_code == 200
    assert upd.json()["is_active"] is False

    active_ids = {g["id"] for g in client.get("/api/v1/masters/gst-rates", headers=auditor_hdrs).json()}
    all_ids = {g["id"] for g in client.get("/api/v1/masters/gst-rates?include_inactive=true", headers=auditor_hdrs).json()}
    assert created_data["id"] not in active_ids
    assert created_data["id"] in all_ids
