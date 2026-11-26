from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import DuplicateRequestError, InsufficientStockError, NotFoundError, PermissionDeniedError, ValidationError
from app.models.auth import User
from app.models.masters import BusinessSetting, Customer, PriceList, Product
from app.models.sales import Order, OrderItem
from app.services.audit_service import log_audit
from app.services.inventory_service import get_current_stock_base
from app.services.unit_conversion import quantize_money, quantize_qty


def lookup_unit_price(db: Session, product: Product, customer: Customer) -> Decimal:
    pl = (
        db.query(PriceList)
        .filter(
            PriceList.product_id == product.id,
            PriceList.customer_type == customer.customer_type,
            PriceList.is_active.is_(True),
        )
        .first()
    )
    return Decimal(pl.unit_price) if pl else Decimal(product.selling_price)


def create_order(
    db: Session,
    *,
    customer_id: int,
    salesman_id: int,
    order_date: date,
    items: list[dict],
    notes: Optional[str],
    idempotency_key: Optional[str],
    submit_immediately: bool,
    actor: User,
) -> Order:
    if idempotency_key:
        existing = db.query(Order).filter(Order.idempotency_key == idempotency_key).first()
        if existing:
            return existing

    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.is_active.is_(True)).first()
    if not customer:
        raise NotFoundError(f"Customer id={customer_id} not found")

    if actor.role.name == "SALESMAN" and customer.assigned_salesman_id not in (None, actor.id):
        raise PermissionDeniedError("Salesman can only create orders for assigned customers")

    if not items:
        raise ValidationError("Order must contain at least one item")

    count = db.query(func.count(Order.id)).scalar() or 0
    order_number = f"ORD-{order_date.strftime('%Y%m%d')}-{count + 1:04d}"

    order = Order(
        order_number=order_number,
        idempotency_key=idempotency_key,
        customer_id=customer_id,
        salesman_id=salesman_id,
        order_date=order_date,
        status="SUBMITTED" if submit_immediately else "DRAFT",
        notes=notes,
        created_by=actor.id,
    )
    db.add(order)
    db.flush()

    subtotal = Decimal("0.00")
    for line in items:
        product = db.query(Product).filter(Product.id == line["product_id"], Product.is_active.is_(True)).first()
        if not product:
            raise NotFoundError(f"Product id={line['product_id']} not found")

        qty = quantize_qty(Decimal(line["quantity"]))
        if qty <= Decimal("0"):
            raise ValidationError("Order quantity must be positive")

        server_price = lookup_unit_price(db, product, customer)
        if line.get("unit_price") is not None:
            requested_price = quantize_money(Decimal(line["unit_price"]))
            if actor.role.name == "SALESMAN" and requested_price != server_price:
                raise PermissionDeniedError(
                    f"Salesmen cannot override server price list for {product.name} (expected {server_price}, got {requested_price})"
                )
            price = requested_price
        else:
            price = server_price
        price = quantize_money(price)
        line_total = quantize_money(qty * price)
        subtotal = quantize_money(subtotal + line_total)

        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=qty,
                unit_code=line.get("unit_code") or "packet",
                unit_price=price,
                line_total=line_total,
            )
        )

    order.subtotal_amount = subtotal
    db.flush()

    log_audit(
        db,
        user_id=actor.id,
        action="ORDER_CREATED",
        entity_type="Order",
        entity_id=order.id,
        new_values={
            "order_number": order.order_number,
            "customer_id": customer_id,
            "status": order.status,
            "subtotal_amount": str(subtotal),
        },
    )
    return order


def submit_order(db: Session, order_id: int, *, actor: User) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if actor.role.name == "SALESMAN" and order.salesman_id != actor.id:
        raise PermissionDeniedError("Cannot submit another salesman's order")
    if order.status != "DRAFT":
        raise ValidationError(f"Only DRAFT orders can be submitted (current status: {order.status})")

    order.status = "SUBMITTED"
    db.flush()
    log_audit(
        db,
        user_id=actor.id,
        action="ORDER_SUBMITTED",
        entity_type="Order",
        entity_id=order.id,
        previous_values={"status": "DRAFT"},
        new_values={"status": "SUBMITTED"},
    )
    return order


def admin_edit_order(
    db: Session,
    order_id: int,
    *,
    items: list[dict],
    notes: Optional[str],
    actor: User,
) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if order.status not in ("DRAFT", "SUBMITTED"):
        raise ValidationError(f"Cannot edit order in status '{order.status}'")

    prev_snapshot = {
        "subtotal_amount": str(order.subtotal_amount),
        "items": [
            {"product_id": it.product_id, "quantity": str(it.quantity), "unit_price": str(it.unit_price)}
            for it in order.items
        ],
    }

    order.items.clear()
    db.flush()

    subtotal = Decimal("0.00")
    for line in items:
        product = db.query(Product).filter(Product.id == line["product_id"]).first()
        if not product:
            raise NotFoundError(f"Product id={line['product_id']} not found")
        qty = quantize_qty(Decimal(line["quantity"]))
        price = quantize_money(Decimal(line["unit_price"]))
        if qty <= Decimal("0") or price < Decimal("0"):
            raise ValidationError("Invalid quantity or price")
        line_total = quantize_money(qty * price)
        subtotal = quantize_money(subtotal + line_total)
        order.items.append(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=qty,
                unit_code=line.get("unit_code") or "packet",
                unit_price=price,
                line_total=line_total,
            )
        )

    order.subtotal_amount = subtotal
    if notes is not None:
        order.notes = notes
    db.flush()

    log_audit(
        db,
        user_id=actor.id,
        action="ORDER_EDITED",
        entity_type="Order",
        entity_id=order.id,
        previous_values=prev_snapshot,
        new_values={
            "subtotal_amount": str(subtotal),
            "items": [
                {"product_id": it.product_id, "quantity": str(it.quantity), "unit_price": str(it.unit_price)}
                for it in order.items
            ],
        },
    )
    return order


def check_order_stock_availability(db: Session, order: Order) -> list[dict]:
    availability = []
    for item in order.items:
        available = get_current_stock_base(db, "FINISHED_GOOD", item.product_id)
        requested = Decimal(item.quantity)
        shortage = max(Decimal("0.0000"), requested - available)
        availability.append(
            {
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else f"Product #{item.product_id}",
                "requested_qty": requested,
                "available_qty": available,
                "shortage_qty": shortage,
                "is_sufficient": shortage == Decimal("0"),
            }
        )
    return availability


def approve_order(db: Session, order_id: int, *, actor: User) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if order.status != "SUBMITTED":
        raise ValidationError(f"Only SUBMITTED orders can be approved (current status: {order.status})")

    setting = db.query(BusinessSetting).first()
    allow_backorder = setting.allow_backorder if setting else False

    availability = check_order_stock_availability(db, order)
    shortages = [row for row in availability if not row["is_sufficient"]]
    if shortages and not allow_backorder:
        msg = "; ".join(
            f"{row['product_name']}: requested {row['requested_qty']}, available {row['available_qty']}, shortage {row['shortage_qty']}"
            for row in shortages
        )
        raise InsufficientStockError(f"Insufficient finished-goods stock to approve order {order.order_number}: {msg}")

    order.status = "APPROVED"
    order.approved_by = actor.id
    order.approved_at = datetime.now(timezone.utc)
    db.flush()

    log_audit(
        db,
        user_id=actor.id,
        action="ORDER_APPROVED",
        entity_type="Order",
        entity_id=order.id,
        previous_values={"status": "SUBMITTED"},
        new_values={"status": "APPROVED"},
    )
    return order


def reject_order(db: Session, order_id: int, *, reason: str, actor: User) -> Order:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise NotFoundError(f"Order id={order_id} not found")
    if order.status not in ("SUBMITTED", "DRAFT"):
        raise ValidationError(f"Cannot reject order in status '{order.status}'")

    prev = order.status
    order.status = "REJECTED"
    order.rejection_reason = reason
    db.flush()

    log_audit(
        db,
        user_id=actor.id,
        action="ORDER_REJECTED",
        entity_type="Order",
        entity_id=order.id,
        previous_values={"status": prev},
        new_values={"status": "REJECTED", "rejection_reason": reason},
    )
    return order
