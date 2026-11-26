from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.orm import Session

from app.models.production import ProductionRun
from app.services.unit_conversion import quantize_money


def get_production_costing_summary(db: Session, run_id: int | None = None) -> list[dict]:
    query = db.query(ProductionRun).filter(ProductionRun.status == "POSTED")
    if run_id is not None:
        query = query.filter(ProductionRun.id == run_id)
    runs = query.order_by(ProductionRun.production_date.desc(), ProductionRun.id.desc()).all()

    results = []
    for run in runs:
        selling_price_before_tax = Decimal(run.product.selling_price) if run.product else Decimal("0.00")
        cost_per_packet = Decimal(run.cost_per_good_unit).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        gross_margin_per_packet = quantize_money(selling_price_before_tax - cost_per_packet)
        gas_power = sum(
            (Decimal(e.amount) for e in run.expenses if e.expense_type == "GAS_POWER"),
            Decimal("0.00"),
        )
        other_overhead = sum(
            (Decimal(e.amount) for e in run.expenses if e.expense_type not in ("LABOUR", "GAS_POWER")),
            Decimal("0.00"),
        )
        results.append(
            {
                "production_run_id": run.id,
                "run_number": run.run_number,
                "production_date": run.production_date.isoformat(),
                "product_id": run.product_id,
                "product_name": run.product.name if run.product else f"Product #{run.product_id}",
                "raw_material_cost": str(run.raw_material_cost),
                "packaging_cost": str(run.packaging_cost),
                "material_and_packaging_cost": str(quantize_money(Decimal(run.raw_material_cost) + Decimal(run.packaging_cost))),
                "labour_cost": str(run.labour_cost),
                "gas_power_cost": str(quantize_money(gas_power)),
                "other_overhead_cost": str(quantize_money(other_overhead)),
                "total_production_cost": str(run.total_production_cost),
                "good_output_qty": str(run.actual_good_output_qty),
                "cost_per_packet": str(cost_per_packet),
                "cost_per_packet_exact": str(run.cost_per_good_unit),
                "selling_price_before_tax": str(selling_price_before_tax),
                "approx_gross_margin_per_packet": str(gross_margin_per_packet),
            }
        )
    return results
