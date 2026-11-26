"""Add batch/expiry tracking and stock adjustment approval columns.

Revision ID: 0002_batch_and_adjustment_approval
Revises: 0001_initial_schema
Create Date: 2026-11-26 09:40:00

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_batch_and_adjustment_approval"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "stock_batches" not in existing_tables:
        op.create_table(
            "stock_batches",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("item_category", sa.String(32), nullable=False),
            sa.Column("item_id", sa.Integer(), nullable=False),
            sa.Column("batch_number", sa.String(64), nullable=False),
            sa.Column("manufactured_date", sa.Date(), nullable=True),
            sa.Column("expiry_date", sa.Date(), nullable=True),
            sa.Column("base_unit_code", sa.String(20), nullable=False),
            sa.Column("quantity_received", sa.Numeric(16, 4), nullable=False, server_default="0.0000"),
            sa.Column("quantity_remaining", sa.Numeric(16, 4), nullable=False, server_default="0.0000"),
            sa.Column("unit_cost_base", sa.Numeric(16, 6), nullable=False, server_default="0.000000"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("item_category", "item_id", "batch_number", name="uq_stock_batch_item_number"),
            sa.CheckConstraint("quantity_remaining >= 0", name="ck_stock_batch_non_negative"),
        )

    mov_cols = {c["name"] for c in inspector.get_columns("stock_movements")}
    if "batch_number" not in mov_cols:
        op.add_column("stock_movements", sa.Column("batch_number", sa.String(64), nullable=True))
    if "expiry_date" not in mov_cols:
        op.add_column("stock_movements", sa.Column("expiry_date", sa.Date(), nullable=True))

    adj_cols = {c["name"] for c in inspector.get_columns("stock_adjustments")}
    if "status" not in adj_cols:
        op.add_column("stock_adjustments", sa.Column("status", sa.String(24), nullable=False, server_default="APPROVED"))
    if "approved_by" not in adj_cols:
        op.add_column("stock_adjustments", sa.Column("approved_by", sa.Integer(), nullable=True))
    if "approved_at" not in adj_cols:
        op.add_column("stock_adjustments", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    if "rejection_reason" not in adj_cols:
        op.add_column("stock_adjustments", sa.Column("rejection_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "stock_batches" in set(inspector.get_table_names()):
        op.drop_table("stock_batches")
