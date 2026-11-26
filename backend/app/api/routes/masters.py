from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import NotFoundError
from app.models.auth import User
from app.models.masters import (
    Customer,
    PackagingMaterial,
    PriceList,
    Product,
    ProductCategory,
    RawMaterial,
    Supplier,
    Unit,
)
from app.schemas.all import (
    CustomerCreate,
    PackagingMaterialCreate,
    ProductCreate,
    ProductUpdate,
    RawMaterialCreate,
    SupplierCreate,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/masters", tags=["Masters"])


@router.get("/units")
def list_units(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    units = db.query(Unit).order_by(Unit.id.asc()).all()
    return [
        {
            "id": u.id,
            "code": u.code,
            "name": u.name,
            "dimension": u.dimension,
            "base_unit_code": u.base_unit_code,
            "conversion_to_base": str(u.conversion_to_base),
            "is_base": u.is_base,
        }
        for u in units
    ]


@router.get("/categories")
def list_categories(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return [{"id": c.id, "name": c.name, "description": c.description} for c in db.query(ProductCategory).filter(ProductCategory.is_active.is_(True)).all()]


@router.get("/products")
def list_products(include_inactive: bool = False, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    q = db.query(Product)
    if not include_inactive:
        q = q.filter(Product.is_active.is_(True))
    products = q.order_by(Product.id.asc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "sku": p.sku,
            "category_id": p.category_id,
            "pack_size_label": p.pack_size_label,
            "pack_weight_grams": str(p.pack_weight_grams),
            "packets_per_carton": p.packets_per_carton,
            "selling_price": str(p.selling_price),
            "gst_rate": str(p.gst_rate),
            "hsn_code": p.hsn_code,
            "unit_id": p.unit_id,
            "unit_code": p.unit.code if p.unit else "packet",
            "reorder_level": str(p.reorder_level),
            "is_active": p.is_active,
        }
        for p in products
    ]


@router.post("/products", status_code=201)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    product = Product(**payload.model_dump(), created_by=actor.id)
    db.add(product)
    db.flush()
    log_audit(db, user_id=actor.id, action="PRODUCT_CREATED", entity_type="Product", entity_id=product.id, new_values=payload.model_dump())
    db.commit()
    return {"id": product.id, "name": product.name, "sku": product.sku}


@router.patch("/products/{product_id}")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise NotFoundError(f"Product id={product_id} not found")
    prev = {"selling_price": str(product.selling_price), "gst_rate": str(product.gst_rate), "is_active": product.is_active}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(product, k, v)
    db.flush()
    log_audit(db, user_id=actor.id, action="PRODUCT_UPDATED", entity_type="Product", entity_id=product.id, previous_values=prev, new_values=updates)
    db.commit()
    return {"id": product.id, "name": product.name, "selling_price": str(product.selling_price)}


@router.get("/customers")
def list_customers(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    q = db.query(Customer).filter(Customer.is_active.is_(True))
    if actor.role.name == "SALESMAN":
        q = q.filter(Customer.assigned_salesman_id == actor.id)
    customers = q.order_by(Customer.id.asc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "customer_type": c.customer_type,
            "gstin": c.gstin,
            "billing_address": c.billing_address,
            "state": c.state,
            "state_code": c.state_code,
            "contact_name": c.contact_name,
            "phone": c.phone,
            "email": c.email,
            "assigned_salesman_id": c.assigned_salesman_id,
            "assigned_salesman_name": c.assigned_salesman.full_name if c.assigned_salesman else None,
            "credit_terms_days": c.credit_terms_days,
        }
        for c in customers
    ]


@router.post("/customers", status_code=201)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    customer = Customer(**payload.model_dump(), created_by=actor.id)
    db.add(customer)
    db.flush()
    log_audit(db, user_id=actor.id, action="CUSTOMER_CREATED", entity_type="Customer", entity_id=customer.id, new_values=payload.model_dump())
    db.commit()
    return {"id": customer.id, "name": customer.name}


@router.get("/suppliers")
def list_suppliers(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    suppliers = db.query(Supplier).filter(Supplier.is_active.is_(True)).order_by(Supplier.id.asc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "gstin": s.gstin,
            "address": s.address,
            "state": s.state,
            "state_code": s.state_code,
            "contact_name": s.contact_name,
            "phone": s.phone,
            "email": s.email,
        }
        for s in suppliers
    ]


@router.post("/suppliers", status_code=201)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    supplier = Supplier(**payload.model_dump(), created_by=actor.id)
    db.add(supplier)
    db.flush()
    log_audit(db, user_id=actor.id, action="SUPPLIER_CREATED", entity_type="Supplier", entity_id=supplier.id, new_values=payload.model_dump())
    db.commit()
    return {"id": supplier.id, "name": supplier.name}


@router.get("/raw-materials")
def list_raw_materials(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    items = db.query(RawMaterial).filter(RawMaterial.is_active.is_(True)).order_by(RawMaterial.id.asc()).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "sku": r.sku,
            "base_unit_id": r.base_unit_id,
            "base_unit_code": r.base_unit.code if r.base_unit else "g",
            "display_unit_code": r.display_unit_code,
            "reorder_level_base": str(r.reorder_level_base),
            "valuation_method": r.valuation_method,
        }
        for r in items
    ]


@router.post("/raw-materials", status_code=201)
def create_raw_material(
    payload: RawMaterialCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    rm = RawMaterial(**payload.model_dump(), created_by=actor.id)
    db.add(rm)
    db.flush()
    log_audit(db, user_id=actor.id, action="RAW_MATERIAL_CREATED", entity_type="RawMaterial", entity_id=rm.id, new_values=payload.model_dump())
    db.commit()
    return {"id": rm.id, "name": rm.name, "sku": rm.sku}


@router.get("/packaging-materials")
def list_packaging_materials(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "PRODUCTION", "AUDITOR", "OWNER")),
):
    items = db.query(PackagingMaterial).filter(PackagingMaterial.is_active.is_(True)).order_by(PackagingMaterial.id.asc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "sku": p.sku,
            "base_unit_id": p.base_unit_id,
            "base_unit_code": p.base_unit.code if p.base_unit else "piece",
            "default_purchase_rate": str(p.default_purchase_rate),
            "reorder_level_base": str(p.reorder_level_base),
        }
        for p in items
    ]


@router.post("/packaging-materials", status_code=201)
def create_packaging_material(
    payload: PackagingMaterialCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "OWNER")),
):
    pm = PackagingMaterial(**payload.model_dump(), created_by=actor.id)
    db.add(pm)
    db.flush()
    log_audit(db, user_id=actor.id, action="PACKAGING_MATERIAL_CREATED", entity_type="PackagingMaterial", entity_id=pm.id, new_values=payload.model_dump())
    db.commit()
    return {"id": pm.id, "name": pm.name, "sku": pm.sku}


@router.get("/price-lists")
def list_price_lists(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    rows = db.query(PriceList).filter(PriceList.is_active.is_(True)).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "product_id": r.product_id,
            "product_name": r.product.name if r.product else "",
            "customer_type": r.customer_type,
            "unit_price": str(r.unit_price),
        }
        for r in rows
    ]
