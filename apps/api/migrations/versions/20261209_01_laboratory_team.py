"""Equipe adicional da ordem de serviço."""
from alembic import op
import sqlalchemy as sa

revision = "20261209_01"
down_revision = "20261126_04"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("laboratory_work_order_team",
        sa.Column("work_order_id", sa.Integer(), sa.ForeignKey("laboratory_work_orders.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("laboratory_technicians.id"), primary_key=True),
    )
    op.create_index("ix_laboratory_work_order_team_technician_id", "laboratory_work_order_team", ["technician_id"])


def downgrade():
    op.drop_table("laboratory_work_order_team")
