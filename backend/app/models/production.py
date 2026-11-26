from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import AuditActorMixin, Base, TimestampMixin


class BOM(Base, TimestampMixin, AuditActorMixin):
    __tablename__ = "boms"
    __table_args__ = (UniqueConstraint("product_id", "version", name="uq_bom_product_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    batch_size_label: Mapped[str] = mapped_column(String(64), nullable=False, default="1 Standard Batch")
    expected_output_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    expected_output_unit_code: Mapped[str] = mapped_column(String(20), nullable=False, default="packet")
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    product = relationship("Product")
    items: Mapped[list["BOMItem"]] = relationship("BOMItem", back_populates="bom", cascade="all, delete-orphan")


class BOMItem(Base, TimestampMixin):
    __tablename__ = "bom_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bom_id: Mapped[int] = mapped_column(Integer, ForeignKey("boms.id", ondelete="CASCADE"), nullable=False, index=True)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    standard_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    standard_quantity_base: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)

    bom: Mapped["BOM"] = relationship("BOM", back_populates="items")


class ProductionRun(Base, TimestampMixin, AuditActorMixin):
    __tablename__ = "production_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True, index=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    bom_id: Mapped[int] = mapped_column(Integer, ForeignKey("boms.id"), nullable=False, index=True)
    batch_multiplier: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=Decimal("1.0000"))
    planned_output_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    actual_good_output_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    scrap_wastage_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    yield_variance_pct: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False, default=Decimal("0.00"))
    has_variance_alert: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    variance_alert_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    production_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    supervisor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="DRAFT", index=True)
    reversed_run_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("production_runs.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    raw_material_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    packaging_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    labour_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    overhead_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    total_production_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    cost_per_good_unit: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    product = relationship("Product")
    bom = relationship("BOM")
    supervisor = relationship("User", foreign_keys=[supervisor_id])
    material_issues: Mapped[list["ProductionMaterialIssue"]] = relationship(
        "ProductionMaterialIssue", back_populates="production_run", cascade="all, delete-orphan"
    )
    outputs: Mapped[list["ProductionOutput"]] = relationship(
        "ProductionOutput", back_populates="production_run", cascade="all, delete-orphan"
    )
    expenses: Mapped[list["ProductionExpense"]] = relationship(
        "ProductionExpense", back_populates="production_run", cascade="all, delete-orphan"
    )


class ProductionMaterialIssue(Base, TimestampMixin):
    __tablename__ = "production_material_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    production_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    planned_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    actual_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    damaged_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    planned_qty_base: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    actual_qty_base: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    damaged_qty_base: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False, default=Decimal("0.0000"))
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    variance_pct: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False, default=Decimal("0.00"))
    exceeds_tolerance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("0.000000"))
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))

    production_run: Mapped["ProductionRun"] = relationship("ProductionRun", back_populates="material_issues")


class ProductionOutput(Base, TimestampMixin):
    __tablename__ = "production_outputs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    production_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id"), nullable=False)
    good_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    damaged_qty: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0.0000"))
    unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    production_run: Mapped["ProductionRun"] = relationship("ProductionRun", back_populates="outputs")


class ProductionExpense(Base, TimestampMixin, AuditActorMixin):
    __tablename__ = "production_expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    production_run_id: Mapped[int] = mapped_column(Integer, ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_type: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)

    production_run: Mapped["ProductionRun"] = relationship("ProductionRun", back_populates="expenses")
