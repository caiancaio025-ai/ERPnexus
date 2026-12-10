"""Separa o PDF artístico enviado ao cliente da cópia interna simplificada."""
from io import BytesIO

from alembic import op
import sqlalchemy as sa
from pypdf import PdfReader

revision = "20261210_03"
down_revision = "20261210_02"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("laboratory_quotes", sa.Column("issued_simple_pdf", sa.LargeBinary(), nullable=True))
    db = op.get_bind()
    # Os dois geradores anteriores gravavam títulos distintos nos metadados.
    # Leia uma revisão por vez e mantenha os bytes do original no formato correto.
    rows = db.execute(sa.text("""
        SELECT q.id, q.revision, q.issued_pdf, w.number
          FROM laboratory_quotes q
          JOIN laboratory_work_orders w ON w.id = q.work_order_id
         WHERE q.issued_pdf IS NOT NULL
    """).execution_options(yield_per=1))
    move = sa.text("""UPDATE laboratory_quotes
                         SET issued_simple_pdf = issued_pdf, issued_pdf = NULL
                       WHERE id = :id""")
    simple_ids = []
    try:
        for row in rows:
            title = PdfReader(BytesIO(row.issued_pdf)).metadata.title
            if title == f"Orçamento {row.number}":
                simple_ids.append({"id": row.id})
            elif title != f"Orçamento {row.number} R{row.revision:02d}":
                raise ValueError(f"Formato do PDF da revisão {row.id} não reconhecido.")
    finally:
        rows.close()
    if simple_ids:
        db.execute(move, simple_ids)


def downgrade():
    op.execute("UPDATE laboratory_quotes SET issued_pdf = issued_simple_pdf WHERE issued_pdf IS NULL")
    op.drop_column("laboratory_quotes", "issued_simple_pdf")
