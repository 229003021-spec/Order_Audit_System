from decimal import Decimal
from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AuditActorMixin, Base, SoftDeleteMixin, TimestampMixin


class BusinessSetting(Base, TimestampMixin):
    __tablename__ = "business_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False, default="FactoryFlow Foods Pvt. Ltd.")
    gstin: Mapped[str] = mapped_column(String(20), nullable=False, default="33AABCF1234D1Z5")
    address: Mapped[str] = mapped_column(Text, nullable=False, default="Plot 14, SIDCO Industrial Estate, Tiruchirappalli, Tamil Nadu 620015")
    state: Mapped[str] = mapped_column(String(64), nullable=False, default="Tamil Nadu")
    state_code: Mapped[str] = mapped_column(String(10), nullable=False, default="33")
    phone: Mapped[str] = mapped_column(String(32), nullable=False, default="+91-431-2400100")
    email: Mapped[str] = mapped_column(String(128), nullable=False, default="accounts@factoryflow.in")
    invoice_prefix: Mapped[str] = mapped_column(String(20), nullable=False, default="FF")
    current_financial_year: Mapped[str] = mapped_column(String(16), nullable=False, default="2026-27")
    variance_tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("3.00"))
    allow_backorder: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Unit(Base, TimestampMixin):
    __tablename__ = "units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    dimension: Mapped[str] = mapped_column(String(32), nullable=False)  # mass, volume, count, pack
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    conversion_to_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("1.000000"))
    is_base: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ProductCategory(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "product_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    products: Mapped[list["Product"]] = relationship("Product", back_populates="category")


class GstRate(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "gst_rates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    cgst_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    sgst_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    igst_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    hsn_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Product(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    category_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("product_categories.id"), nullable=True)
    gst_rate_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("gst_rates.id"), nullable=True)
    pack_size_label: Mapped[str] = mapped_column(String(64), nullable=False, default="200 g")
    pack_weight_grams: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=Decimal("200.000"))
    packets_per_carton: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("5.00"))
    hsn_code: Mapped[str] = mapped_column(String(20), nullable=False, default="21069099")
    unit_id: Mapped[int] = mapped_column(Integer, ForeignKey("units.id"), nullable=False)
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("50.0000"))

    category: Mapped["ProductCategory | None"] = relationship("ProductCategory", back_populates="products")
    gst_slab: Mapped["GstRate | None"] = relationship("GstRate")
    unit: Mapped["Unit"] = relationship("Unit")


class RawMaterial(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "raw_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    base_unit_id: Mapped[int] = mapped_column(Integer, ForeignKey("units.id"), nullable=False)
    display_unit_code: Mapped[str] = mapped_column(String(20), nullable=False, default="kg")
    reorder_level_base: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    valuation_method: Mapped[str] = mapped_column(String(32), nullable=False, default="WEIGHTED_AVERAGE")

    base_unit: Mapped["Unit"] = relationship("Unit")


class PackagingMaterial(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "packaging_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    base_unit_id: Mapped[int] = mapped_column(Integer, ForeignKey("units.id"), nullable=False)
    default_purchase_rate: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    reorder_level_base: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))

    base_unit: Mapped["Unit"] = relationship("Unit")


class Customer(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    customer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="RETAILER")
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    billing_address: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    state_code: Mapped[str] = mapped_column(String(10), nullable=False)
    contact_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    assigned_salesman_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    credit_terms_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)

    assigned_salesman = relationship("User", foreign_keys=[assigned_salesman_id])


class Supplier(Base, TimestampMixin, SoftDeleteMixin, AuditActorMixin):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    state_code: Mapped[str] = mapped_column(String(10), nullable=False, default="33")
    contact_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)


class PriceList(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "price_lists"
    __table_args__ = (UniqueConstraint("product_id", "customer_type", name="uq_price_list_product_cust_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    customer_type: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    product: Mapped["Product"] = relationship("Product")
