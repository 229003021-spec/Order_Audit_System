from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditActorMixin, Base, TimestampMixin, utcnow


class StockMovement(Base):
    """Immutable inventory ledger entry. Every stock change flows through here."""
    __tablename__ = "stock_movements"
    __table_args__ = (
        Index("ix_stock_movements_item", "item_category", "item_id", "transaction_date"),
        Index("ix_stock_movements_source", "source_document_type", "source_document_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    quantity_abs: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("0.000000"))
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_document_type: Mapped[str] = mapped_column(String(48), nullable=False)
    source_document_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    batch_number: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    created_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StockBalance(Base, TimestampMixin):
    """Reconciled cached balance + weighted average valuation per item in base units."""
    __tablename__ = "stock_balances"
    __table_args__ = (
        UniqueConstraint("item_category", "item_id", name="uq_stock_balance_item"),
        CheckConstraint("quantity_on_hand >= 0", name="ck_stock_balance_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity_on_hand: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False, default=Decimal("0.0000"))
    avg_unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("0.000000"))
    total_inventory_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))


class StockBatch(Base, TimestampMixin):
    """Batch & expiry ledger for FEFO (First Expiry, First Out) traceability."""
    __tablename__ = "stock_batches"
    __table_args__ = (
        UniqueConstraint("item_category", "item_id", "batch_number", name="uq_stock_batch_item_number"),
        CheckConstraint("quantity_remaining >= 0", name="ck_stock_batch_non_negative"),
        Index("ix_stock_batch_fefo", "item_category", "item_id", "expiry_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False)
    manufactured_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity_received: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False, default=Decimal("0.0000"))
    quantity_remaining: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False, default=Decimal("0.0000"))
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("0.000000"))


class StockAdjustment(Base, TimestampMixin, AuditActorMixin):
    __tablename__ = "stock_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    adjustment_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    item_category: Mapped[str] = mapped_column(String(32), nullable=False)
    item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_delta_base: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False)
    base_unit_code: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(16, 6), nullable=False, default=Decimal("0.000000"))
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    adjustment_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="APPROVED", index=True)  # PENDING | APPROVED | REJECTED
    approved_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
