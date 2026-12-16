"""Etapas controladas pelo laboratório. Preserva sinalizadores personalizados."""
from sqlalchemy import select

from app.laboratory.models import LaboratoryStatusHistory, LaboratoryWorkOrderSubstatus
from app.purchasing.material_models import MaterialRequest

FLAGS = {"awaiting_quote", "quote_ready", "quote_sent", "awaiting_parts", "awaiting_repair",
         "awaiting_order", "awaiting_delivery", "delivered"}


def replace_flags(order, flags, user_id):
    existing = {row.code: row for row in order.substatuses if row.code in FLAGS}
    changed = False
    for code, row in existing.items():
        if row.is_active != (code in flags):
            row.is_active = code in flags
            row.updated_by = user_id
            changed = True
    for code in flags - existing.keys():
        order.substatuses.append(LaboratoryWorkOrderSubstatus(
            work_order_id=order.id, code=code, is_active=True, updated_by=user_id))
        changed = True
    return changed


async def stage_flags(db, order, user_id):
    flags = set()
    if order.status == "in_analysis":
        flags.add("awaiting_quote")
    elif order.status == "awaiting_approval":
        flags.add("quote_ready")
    elif order.status == "approved":
        pending = await db.scalar(select(MaterialRequest.id).where(
            MaterialRequest.work_order_id == order.id,
            MaterialRequest.status.in_(("approved", "purchasing", "purchased", "in_transit")),
        ).limit(1))
        flags.add("awaiting_parts" if pending else "awaiting_repair")
    elif order.status == "invoiced":
        flags.add("delivered" if order.delivered_at else "awaiting_delivery")
    return replace_flags(order, flags, user_id)


def quote_issued(db, order, user_id):
    if order.is_inactive or order.is_cancelled or order.status not in {
        "received", "awaiting_analysis", "in_analysis", "awaiting_quote", "awaiting_approval",
        "quote_sent", "warranty", "rejected",
    }:
        return
    if order.status != "awaiting_approval":
        db.add(LaboratoryStatusHistory(work_order_id=order.id, previous_status=order.status,
            new_status="awaiting_approval", note="Orçamento emitido.", user_id=user_id))
        order.status = "awaiting_approval"
    replace_flags(order, {"quote_ready"}, user_id)
