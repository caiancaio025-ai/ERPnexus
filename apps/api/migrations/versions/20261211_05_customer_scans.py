"""Digitalização de documentos diretamente na ficha do cliente."""
import sqlalchemy as sa
from alembic import op

revision = "20261211_05"
down_revision = "20261211_04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("laboratory_scans", sa.Column("customer_id", sa.Integer(), sa.ForeignKey("laboratory_customers.id", ondelete="CASCADE")))
    op.add_column("laboratory_scans", sa.Column("document_fields", sa.JSON()))
    op.alter_column("laboratory_scans", "work_order_id", nullable=True)
    op.create_check_constraint("ck_scan_single_target", "laboratory_scans", "(work_order_id IS NULL) <> (customer_id IS NULL)")


def downgrade():
    op.execute("DELETE FROM laboratory_scans WHERE work_order_id IS NULL")
    op.drop_constraint("ck_scan_single_target", "laboratory_scans", type_="check")
    op.alter_column("laboratory_scans", "work_order_id", nullable=False)
    op.drop_column("laboratory_scans", "document_fields")
    op.drop_column("laboratory_scans", "customer_id")
