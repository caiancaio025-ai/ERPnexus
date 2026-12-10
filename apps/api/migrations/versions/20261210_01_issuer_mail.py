"""Presets e credenciais de envio por empresa."""
from alembic import op
import sqlalchemy as sa

revision = "20261210_01"
down_revision = "20261209_03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("issuer_mail_profiles",
        sa.Column("company_code", sa.String(40), sa.ForeignKey("commercial_company_profiles.company_code"), primary_key=True),
        sa.Column("sender", sa.String(254), nullable=True),
        sa.Column("encrypted_password", sa.Text(), nullable=True),
        sa.Column("body_template", sa.Text(), nullable=False))


def downgrade():
    op.drop_table("issuer_mail_profiles")
