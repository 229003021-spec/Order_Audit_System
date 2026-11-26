from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.models.masters import Product
from app.models.production import BOM, BOMItem
from app.services.audit_service import log_audit
from app.services.inventory_service import resolve_item_meta
from app.services.unit_conversion import to_base_unit


def create_bom(
    db: Session,
    *,
    product_id: int,
    version: str,
    batch_size_label: str,
    expected_output_qty: Decimal,
    expected_output_unit_code: str,
    effective_date: date,
    is_active: bool,
    notes: Optional[str],
    items: list[dict],
    user_id: Optional[int],
) -> BOM:
    product = db.query(Product).filter(Product.id == product_id, Product.is_active.is_(True)).first()
    if not product:
        raise NotFoundError(f"Product id={product_id} not found")
    if not items:
        raise ValidationError("BOM must have at least one material item")

    existing = db.query(BOM).filter(BOM.product_id == product_id, BOM.version == version).first()
    if existing:
        raise ValidationError(f"BOM version '{version}' already exists for product '{product.name}'")

    if is_active:
        db.query(BOM).filter(BOM.product_id == product_id, BOM.is_active.is_(True)).update({"is_active": False})

    bom = BOM(
        product_id=product_id,
        version=version,
        batch_size_label=batch_size_label,
        expected_output_qty=Decimal(expected_output_qty),
        expected_output_unit_code=expected_output_unit_code,
        effective_date=effective_date,
        is_active=is_active,
        notes=notes,
        created_by=user_id,
    )
    db.add(bom)
    db.flush()

    for line in items:
        cat = line["item_category"]
        if cat not in ("RAW_MATERIAL", "PACKAGING_MATERIAL"):
            raise ValidationError(f"Invalid BOM item category '{cat}'")
        _, _, base_unit_code, _ = resolve_item_meta(db, cat, line["item_id"])
        std_qty = Decimal(line["standard_quantity"])
        if std_qty <= Decimal("0"):
            raise ValidationError("BOM standard quantity must be positive")
        std_base = to_base_unit(db, std_qty, line["unit_code"], base_unit_code)

        db.add(
            BOMItem(
                bom_id=bom.id,
                item_category=cat,
                item_id=line["item_id"],
                standard_quantity=std_qty,
                unit_code=line["unit_code"],
                standard_quantity_base=std_base,
                base_unit_code=base_unit_code,
            )
        )

    db.flush()
    log_audit(
        db,
        user_id=user_id,
        action="BOM_CREATED",
        entity_type="BOM",
        entity_id=bom.id,
        new_values={
            "product_id": product_id,
            "version": version,
            "expected_output_qty": str(expected_output_qty),
        },
    )
    return bom


def activate_bom(db: Session, bom_id: int, *, user_id: Optional[int]) -> BOM:
    bom = db.query(BOM).filter(BOM.id == bom_id).first()
    if not bom:
        raise NotFoundError(f"BOM id={bom_id} not found")
    db.query(BOM).filter(BOM.product_id == bom.product_id, BOM.is_active.is_(True)).update({"is_active": False})
    bom.is_active = True
    db.flush()
    log_audit(
        db,
        user_id=user_id,
        action="BOM_ACTIVATED",
        entity_type="BOM",
        entity_id=bom.id,
        new_values={"version": bom.version, "is_active": True},
    )
    return bom
