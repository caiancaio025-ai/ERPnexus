"""Configuração e fila transacional do bot da equipe."""
from alembic import op
import sqlalchemy as sa

revision = "20261211_01"
down_revision = "20261210_03"
branch_labels = None
depends_on = None


def upgrade():
    config = op.create_table("notification_telegram_config",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("routes", sa.JSON(), nullable=False),
        sa.Column("resume_at", sa.DateTime(timezone=True)),
        sa.Column("last_sent", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(180)))
    op.bulk_insert(config, [{"id": 1, "routes": {}}])
    op.create_table("notification_telegram_queue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("module", sa.String(40), nullable=False),
        sa.Column("route", sa.String(160), nullable=False),
        sa.Column("message", sa.String(300), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_try", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_notification_telegram_queue_next_try", "notification_telegram_queue", ["next_try"])


def downgrade():
    op.drop_table("notification_telegram_queue")
    op.drop_table("notification_telegram_config")
