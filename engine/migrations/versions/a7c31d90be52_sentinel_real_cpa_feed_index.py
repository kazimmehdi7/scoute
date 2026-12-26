"""sentinel: replace estimated competitor data with the user's reported ad cost; add feed index

Revision ID: a7c31d90be52
Revises: f1a380163a26
"""
from alembic import op
import sqlalchemy as sa

revision = "a7c31d90be52"
down_revision = "f1a380163a26"
branch_labels = None
depends_on = None

REMOVED = [
    sa.Column("retail_price", sa.Float(), nullable=False, server_default="0"),
    sa.Column("supplier_cost", sa.Float(), nullable=False, server_default="0"),
    sa.Column("shipping_cost", sa.Float(), nullable=False, server_default="0"),
    sa.Column("target_cpa", sa.Float(), nullable=False, server_default="0"),
    sa.Column("current_cpa", sa.Float(), nullable=False, server_default="0"),
    sa.Column("saturation_score", sa.Float(), nullable=False, server_default="0"),
    sa.Column("competitor_count", sa.Integer(), nullable=False, server_default="0"),
    sa.Column("active_ad_count", sa.Integer(), nullable=False, server_default="0"),
    sa.Column("supplier_status", sa.String(length=40), nullable=False, server_default="STABLE"),
    sa.Column("health", sa.JSON(), nullable=False, server_default="{}"),
    sa.Column("recommendations", sa.JSON(), nullable=False, server_default="[]"),
]


def upgrade() -> None:
    op.create_index("ix_opportunities_feed", "opportunities", ["origin", "category", "feed_date"])
    with op.batch_alter_table("sentinel_products") as batch:
        batch.add_column(sa.Column("reported_cpa", sa.Float(), nullable=True))
        batch.alter_column("asin", existing_type=sa.String(length=20), type_=sa.String(length=50), existing_nullable=False)
        for column in REMOVED:
            batch.drop_column(column.name)


def downgrade() -> None:
    with op.batch_alter_table("sentinel_products") as batch:
        for column in REMOVED:
            batch.add_column(column.copy())
        batch.alter_column("asin", existing_type=sa.String(length=50), type_=sa.String(length=20), existing_nullable=False)
        batch.drop_column("reported_cpa")
    op.drop_index("ix_opportunities_feed", table_name="opportunities")
