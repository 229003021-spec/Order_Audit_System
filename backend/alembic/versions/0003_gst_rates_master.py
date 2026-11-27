"""Add gst_rates master table and optional products.gst_rate_id foreign key.

Revision ID: 0003_gst_rates_master
Revises: 0002_batch_and_adjustment_approval
Create Date: 2026-11-27 12:40:00

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0003_gst_rates_master"
down_revision: Union[str, None] = "0002_batch_and_adjustment_approval"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "gst_rates" not in existing_tables:
        op.create_table(
            "gst_rates",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(100), nullable=False, unique=True),
            sa.Column("rate_percent", sa.Numeric(5, 2), nullable=False),
            sa.Column("cgst_percent", sa.Numeric(5, 2), nullable=False),
            sa.Column("sgst_percent", sa.Numeric(5, 2), nullable=False),
            sa.Column("igst_percent", sa.Numeric(5, 2), nullable=False),
            sa.Column("hsn_code", sa.String(20), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    prod_cols = {c["name"] for c in inspector.get_columns("products")}
    if "gst_rate_id" not in prod_cols:
        op.add_column("products", sa.Column("gst_rate_id", sa.Integer(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "products" in existing_tables:
        prod_cols = {c["name"] for c in inspector.get_columns("products")}
        if "gst_rate_id" in prod_cols:
            with op.batch_alter_table("products") as batch_op:
                batch_op.drop_column("gst_rate_id")

    if "gst_rates" in existing_tables:
        op.drop_table("gst_rates")
