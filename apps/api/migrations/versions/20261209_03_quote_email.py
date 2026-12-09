"""Envio SMTP por revisão e destinatário."""
from alembic import op
import sqlalchemy as sa

revision = "20261209_03"
down_revision = "20261209_02"
branch_labels = None
depends_on = None
tables = ("laboratory_quotes", "laboratory_grouped_quotes", "commercial_quotes")


def upgrade():
    for table in tables:
        op.add_column(table, sa.Column("email_history", sa.JSON(), nullable=True))
        op.add_column(table, sa.Column("emailed_at", sa.DateTime(timezone=True), nullable=True))
    for table in ("laboratory_quotes", "commercial_quotes"):
        op.add_column(table, sa.Column("issued_pdf", sa.LargeBinary(), nullable=True))
    op.add_column("laboratory_quotes", sa.Column("issued_customer_id", sa.Integer(), nullable=True))
    # Até esta revisão emitir o PDF podia ativar o sinalizador sem envio.
    op.execute("UPDATE laboratory_work_order_substatuses SET code='quote_issued_legacy' WHERE code='quote_sent'")


def downgrade():
    op.drop_column("laboratory_quotes", "issued_customer_id")
    for table in ("laboratory_quotes", "commercial_quotes"):
        op.drop_column(table, "issued_pdf")
    for table in tables:
        op.drop_column(table, "emailed_at")
        op.drop_column(table, "email_history")
