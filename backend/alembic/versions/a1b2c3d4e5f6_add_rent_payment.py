"""add rent amount and rent paid to rentals

Revision ID: a1b2c3d4e5f6
Revises: 2d9ac44ed184
"""
from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "2d9ac44ed184"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("rentals", sa.Column("rent_amount", sa.Numeric(10, 2), nullable=False, server_default="0"))
    op.add_column("rentals", sa.Column("rent_paid", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Fill in rent for existing rentals from the current listing rate
    op.execute("""
        UPDATE rentals SET rent_amount =
            (rentals.due_date - rentals.start_date) * listings.daily_rate * rentals.quantity
        FROM listings WHERE listings.id = rentals.listing_id
    """)


def downgrade() -> None:
    op.drop_column("rentals", "rent_paid")
    op.drop_column("rentals", "rent_amount")
