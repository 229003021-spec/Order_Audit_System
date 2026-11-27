from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.production import ProductionRun
from app.models.purchases import Purchase
from app.models.sales import Invoice, Order
from app.services.inventory_service import get_stock_summary
from app.services.payment_service import get_customer_receivables_and_ageing
from app.services.unit_conversion import quantize_money


def get_owner_dashboard_metrics(
    db: Session,
    *,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    ref_day = end_date or date.today()

    # Today's sales & orders (or within ref_day)
    today_sales = (
        db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
        .filter(Invoice.status == "POSTED", Invoice.invoice_date == ref_day)
        .scalar()
    )
    today_orders = db.query(func.count(Order.id)).filter(Order.order_date == ref_day).scalar() or 0
    pending_approvals = db.query(func.count(Order.id)).filter(Order.status == "SUBMITTED").scalar() or 0

    runs_q = db.query(ProductionRun).filter(ProductionRun.status == "POSTED")
    if start_date:
        runs_q = runs_q.filter(ProductionRun.production_date >= start_date)
    if end_date:
        runs_q = runs_q.filter(ProductionRun.production_date <= end_date)
    runs = runs_q.order_by(ProductionRun.production_date.asc(), ProductionRun.id.asc()).all()

    variance_alerts = [
        {
            "run_id": r.id,
            "run_number": r.run_number,
            "production_date": r.production_date.isoformat(),
            "product_name": r.product.name if r.product else "",
            "yield_variance_pct": str(r.yield_variance_pct),
            "summary": r.variance_alert_summary,
        }
        for r in runs
        if r.has_variance_alert
    ]

    latest_cost_per_packet = str(runs[-1].cost_per_good_unit) if runs else "0.0000"

    stock_all = get_stock_summary(db)
    raw_stock_value = sum((Decimal(s["total_inventory_value"]) for s in stock_all if s["item_category"] == "RAW_MATERIAL"), Decimal("0.00"))
    packaging_stock_value = sum((Decimal(s["total_inventory_value"]) for s in stock_all if s["item_category"] == "PACKAGING_MATERIAL"), Decimal("0.00"))
    packaging_stock_qty = sum((Decimal(s["quantity_on_hand_base"]) for s in stock_all if s["item_category"] == "PACKAGING_MATERIAL"), Decimal("0.0000"))
    fg_qty_total = sum((Decimal(s["quantity_on_hand_base"]) for s in stock_all if s["item_category"] == "FINISHED_GOOD"), Decimal("0.0000"))
    low_stock_alerts = [
        {
            "item_category": s["item_category"],
            "item_id": s["item_id"],
            "item_name": s["item_name"],
            "available": f"{s['display_quantity']} {s['display_unit_code']}",
            "reorder_level_base": str(s["reorder_level_base"]),
        }
        for s in stock_all
        if s["is_low_stock"]
    ]

    ageing = get_customer_receivables_and_ageing(db, as_of_date=end_date)
    total_outstanding = sum((Decimal(a["total_outstanding"]) for a in ageing), Decimal("0.00"))

    # Monthly sales trend & period total sales
    inv_q = db.query(Invoice).filter(Invoice.status == "POSTED")
    if start_date:
        inv_q = inv_q.filter(Invoice.invoice_date >= start_date)
    if end_date:
        inv_q = inv_q.filter(Invoice.invoice_date <= end_date)
    period_invoices = inv_q.all()
    total_sales = sum((Decimal(inv.total_amount) for inv in period_invoices), Decimal("0.00"))
    monthly_sales_map: dict[str, Decimal] = {}
    for inv in period_invoices:
        ym = inv.invoice_date.strftime("%Y-%m")
        monthly_sales_map[ym] = quantize_money(monthly_sales_map.get(ym, Decimal("0.00")) + Decimal(inv.total_amount))

    monthly_sales_trend = [{"month": k, "sales": float(v)} for k, v in sorted(monthly_sales_map.items())]

    # Total posted purchases in period
    pur_q = db.query(func.coalesce(func.sum(Purchase.total_amount), 0)).filter(Purchase.status == "POSTED")
    if start_date:
        pur_q = pur_q.filter(Purchase.purchase_date >= start_date)
    if end_date:
        pur_q = pur_q.filter(Purchase.purchase_date <= end_date)
    total_purchases = Decimal(pur_q.scalar() or 0)

    # Recent audit/business transactions
    recent_logs = db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(8).all()
    recent_transactions = [
        {
            "id": log.id,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "username": log.user.username if log.user else "system",
            "created_at": log.created_at.isoformat(),
        }
        for log in recent_logs
    ]

    prod_trend_map: dict[str, Decimal] = {}
    for r in runs:
        ym = r.production_date.strftime("%Y-%m")
        prod_trend_map[ym] = prod_trend_map.get(ym, Decimal("0.0000")) + Decimal(r.actual_good_output_qty)
    production_output_trend = [{"month": k, "good_output": float(v)} for k, v in sorted(prod_trend_map.items())]

    return {
        "as_of_date": ref_day.isoformat(),
        "todays_sales": str(quantize_money(Decimal(today_sales or 0))),
        "total_sales": str(quantize_money(total_sales)),
        "total_purchases": str(quantize_money(total_purchases)),
        "todays_orders": today_orders,
        "pending_approvals": pending_approvals,
        "production_runs_count": len(runs),
        "raw_material_stock_value": str(quantize_money(raw_stock_value)),
        "packaging_stock_value": str(quantize_money(packaging_stock_value)),
        "packaging_stock_qty": str(packaging_stock_qty),
        "finished_goods_stock_qty": str(fg_qty_total),
        "low_stock_alerts": low_stock_alerts,
        "variance_alerts": variance_alerts,
        "latest_cost_per_packet": latest_cost_per_packet,
        "customer_outstanding_balance": str(quantize_money(total_outstanding)),
        "monthly_sales_trend": monthly_sales_trend,
        "production_output_trend": production_output_trend,
        "recent_transactions": recent_transactions,
        "stock_snapshot": stock_all,
    }
