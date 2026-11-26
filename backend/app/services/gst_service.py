from decimal import Decimal
from typing import Optional
from sqlalchemy.orm import Session

from app.models.masters import BusinessSetting, Customer, Product
from app.services.unit_conversion import quantize_money


def compute_gst_breakdown(
    *,
    taxable_value: Decimal,
    gst_rate: Decimal,
    supplier_state: str,
    supplier_state_code: str,
    customer_state: str,
    customer_state_code: str,
) -> dict:
    """
    Calculate GST split using Decimal arithmetic and ROUND_HALF_UP to 2 decimals.
    Intra-state: CGST = rate/2, SGST = rate/2, IGST = 0.
    Inter-state: CGST = 0, SGST = 0, IGST = rate.
    """
    taxable = quantize_money(Decimal(taxable_value))
    rate = Decimal(gst_rate)

    same_state = (
        supplier_state_code.strip() == customer_state_code.strip()
        or supplier_state.strip().lower() == customer_state.strip().lower()
    )

    if same_state:
        half_rate = rate / Decimal("2")
        cgst_amount = quantize_money(taxable * half_rate / Decimal("100"))
        sgst_amount = quantize_money(taxable * half_rate / Decimal("100"))
        igst_amount = Decimal("0.00")
        return {
            "supply_type": "INTRA_STATE",
            "cgst_rate": half_rate,
            "sgst_rate": half_rate,
            "igst_rate": Decimal("0.00"),
            "cgst_amount": cgst_amount,
            "sgst_amount": sgst_amount,
            "igst_amount": igst_amount,
            "total_tax": quantize_money(cgst_amount + sgst_amount),
            "line_total": quantize_money(taxable + cgst_amount + sgst_amount),
        }

    igst_amount = quantize_money(taxable * rate / Decimal("100"))
    return {
        "supply_type": "INTER_STATE",
        "cgst_rate": Decimal("0.00"),
        "sgst_rate": Decimal("0.00"),
        "igst_rate": rate,
        "cgst_amount": Decimal("0.00"),
        "sgst_amount": Decimal("0.00"),
        "igst_amount": igst_amount,
        "total_tax": igst_amount,
        "line_total": quantize_money(taxable + igst_amount),
    }


def get_business_settings(db: Session) -> BusinessSetting:
    setting = db.query(BusinessSetting).first()
    if not setting:
        setting = BusinessSetting()
        db.add(setting)
        db.flush()
    return setting


def preview_order_tax(db: Session, customer: Customer, items: list[tuple[Product, Decimal, Decimal]]) -> dict:
    setting = get_business_settings(db)
    total_taxable = Decimal("0.00")
    total_cgst = Decimal("0.00")
    total_sgst = Decimal("0.00")
    total_igst = Decimal("0.00")
    supply_type = "INTRA_STATE"

    for product, qty, unit_price in items:
        taxable = quantize_money(Decimal(qty) * Decimal(unit_price))
        gst = compute_gst_breakdown(
            taxable_value=taxable,
            gst_rate=Decimal(product.gst_rate),
            supplier_state=setting.state,
            supplier_state_code=setting.state_code,
            customer_state=customer.state,
            customer_state_code=customer.state_code,
        )
        supply_type = gst["supply_type"]
        total_taxable = quantize_money(total_taxable + taxable)
        total_cgst = quantize_money(total_cgst + gst["cgst_amount"])
        total_sgst = quantize_money(total_sgst + gst["sgst_amount"])
        total_igst = quantize_money(total_igst + gst["igst_amount"])

    return {
        "supply_type": supply_type,
        "taxable_value": total_taxable,
        "cgst_amount": total_cgst,
        "sgst_amount": total_sgst,
        "igst_amount": total_igst,
        "total_amount": quantize_money(total_taxable + total_cgst + total_sgst + total_igst),
    }
