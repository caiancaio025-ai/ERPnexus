"""Autorizações temporárias de digitalização."""
from alembic import op
import sqlalchemy as sa

revision = "20261211_04"
down_revision = "20261211_03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("laboratory_scans",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("secret_hash", sa.String(64), nullable=False),
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_laboratory_scans_expires_at", "laboratory_scans", ["expires_at"])


def downgrade():
    op.drop_table("laboratory_scans")
