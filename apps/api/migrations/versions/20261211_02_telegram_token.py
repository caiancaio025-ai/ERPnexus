"""Token opcional do bot configurado pela gestão no ERP."""
from alembic import op
import sqlalchemy as sa

revision = "20261211_02"
down_revision = "20261211_01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("notification_telegram_config", sa.Column("encrypted_token", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("notification_telegram_config", "encrypted_token")
