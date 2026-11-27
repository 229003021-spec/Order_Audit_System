from decimal import Decimal
from tests.conftest import login_token
from app.seeds.benchmark_seed import seed_benchmark_data


def test_owner_dashboard_totals_and_recent_transactions(client, db_session):
    seed_benchmark_data(db_session, run_operations=True)
    owner_hdrs = login_token(client, "owner")

    resp = client.get("/api/v1/dashboard/owner?start_date=2026-11-01&end_date=2026-11-30", headers=owner_hdrs)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    # Benchmark totals: Retailer A invoice = 7875.00; Flour purchase = 60 * 45 = 2700.00
    assert Decimal(data["total_sales"]) == Decimal("7875.00")
    assert Decimal(data["total_purchases"]) == Decimal("2700.00")
    assert Decimal(data["customer_outstanding_balance"]) == Decimal("3875.00")
    assert Decimal(data["finished_goods_stock_qty"]) == Decimal("88.0000")
    assert data["pending_approvals"] == 1
    assert data["production_runs_count"] == 1
    assert len(data["recent_transactions"]) >= 1
