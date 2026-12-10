"""Mensagem de acompanhamento por empresa emissora."""
from alembic import op
import sqlalchemy as sa

revision = "20261210_02"
down_revision = "20261210_01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("issuer_mail_profiles", sa.Column("follow_up_template", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("issuer_mail_profiles", "follow_up_template")
