"""Análise técnica confirmada por OS."""
from alembic import op
import sqlalchemy as sa

revision = "20261211_03"
down_revision = "20261211_02"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("laboratory_work_orders", sa.Column("analysis_description", sa.Text()))
    op.add_column("laboratory_work_orders", sa.Column("suggested_part_value", sa.Numeric(14, 2)))
    op.add_column("laboratory_work_orders", sa.Column("analysis_confirmed_at", sa.DateTime(timezone=True)))
    op.add_column("laboratory_work_orders", sa.Column("analysis_confirmed_by", sa.String(255)))


def downgrade():
    for field in ("analysis_confirmed_by", "analysis_confirmed_at", "suggested_part_value", "analysis_description"):
        op.drop_column("laboratory_work_orders", field)

