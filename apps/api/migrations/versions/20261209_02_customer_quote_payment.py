"""Condições de pagamento para novos orçamentos."""
from alembic import op
import sqlalchemy as sa

revision = "20261209_02"
down_revision = "20261209_01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("laboratory_customers", sa.Column("quote_payment_terms", sa.String(200), nullable=True))

    for table in ("laboratory_quotes", "commercial_quotes", "laboratory_quote_groups"):
        op.add_column(table, sa.Column("payment_terms_fixed", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    for table in ("laboratory_quotes", "commercial_quotes", "laboratory_quote_groups"):
        op.drop_column(table, "payment_terms_fixed")
    op.drop_column("laboratory_customers", "quote_payment_terms")
