"""Etapas da OS e registro manual do Serasa."""
from alembic import op
import sqlalchemy as sa

revision = "20261216_01"
down_revision = "20261211_05"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("laboratory_customers", sa.Column("serasa_color", sa.String(10)))
    op.add_column("laboratory_customers", sa.Column("serasa_checked_on", sa.Date()))
    op.execute("""
        INSERT INTO laboratory_workflow_options
          (kind, code, label, sort_order, is_active, is_system)
        VALUES
          ('substatus','awaiting_quote','Ag. orçamento',10,true,true),
          ('substatus','quote_ready','Orçamento feito',20,true,true),
          ('substatus','quote_sent','Orçamento enviado',30,true,true),
          ('substatus','awaiting_parts','Ag. peça',40,true,true),
          ('substatus','awaiting_repair','Ag. reparo',50,true,true),
          ('substatus','awaiting_order','Ag. Pedido',60,true,true),
          ('substatus','awaiting_delivery','Ag. entregar',70,true,true),
          ('substatus','delivered','Entregue',80,true,true)
        ON CONFLICT (kind,code) DO UPDATE SET label=excluded.label, is_active=true, is_system=true
    """)
    op.execute("""
        UPDATE laboratory_work_orders AS w
        SET status = CASE
          WHEN status IN ('awaiting_parts','awaiting_repair') THEN 'approved'
          WHEN status = 'delivered' THEN 'invoiced'
          WHEN status = 'quote_sent' OR EXISTS (
            SELECT 1 FROM laboratory_quotes q WHERE q.work_order_id=w.id AND q.emitted_at IS NOT NULL
          ) OR EXISTS (
            SELECT 1 FROM laboratory_grouped_quote_work_orders m
            JOIN laboratory_grouped_quotes q ON q.id=m.quote_id
            WHERE m.work_order_id=w.id AND q.emitted_at IS NOT NULL
          ) THEN 'awaiting_approval'
          ELSE 'in_analysis' END,
          version=version+1
        WHERE status IN ('awaiting_quote','in_analysis','quote_sent','awaiting_parts','awaiting_repair')
           OR (status='delivered' AND invoiced_at IS NOT NULL)
    """)
    op.execute("""
        INSERT INTO laboratory_work_order_substatuses (work_order_id,code,is_active)
        SELECT w.id, CASE
          WHEN w.status='in_analysis' THEN 'awaiting_quote'
          WHEN w.status='awaiting_approval' THEN 'quote_ready'
          WHEN w.status='approved' AND EXISTS (
            SELECT 1 FROM material_requests r WHERE r.work_order_id=w.id
              AND r.status IN ('approved','purchasing','purchased','in_transit')
          ) THEN 'awaiting_parts'
          WHEN w.status='approved' THEN 'awaiting_repair'
          WHEN w.delivered_at IS NOT NULL OR EXISTS (
            SELECT 1 FROM laboratory_work_order_substatuses s
            WHERE s.work_order_id=w.id AND s.code='delivered' AND s.is_active
          ) THEN 'delivered'
          ELSE 'awaiting_delivery' END, true
        FROM laboratory_work_orders w
        WHERE w.status IN ('in_analysis','awaiting_approval','approved','invoiced')
        ON CONFLICT (work_order_id,code) DO UPDATE SET is_active=true
    """)
    op.execute("""
        UPDATE laboratory_work_order_substatuses s SET is_active=false
        FROM laboratory_work_orders w WHERE w.id=s.work_order_id AND s.is_active AND
          ((s.code='quote_sent' AND w.status <> 'awaiting_approval')
           OR (s.code='awaiting_delivery' AND (w.status <> 'invoiced' OR EXISTS (
             SELECT 1 FROM laboratory_work_order_substatuses d
             WHERE d.work_order_id=w.id AND d.code='delivered' AND d.is_active))))
    """)


def downgrade():
    op.drop_column("laboratory_customers", "serasa_checked_on")
    op.drop_column("laboratory_customers", "serasa_color")
