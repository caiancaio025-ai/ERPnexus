from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select, exists
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.laboratory.models import LaboratoryStatusHistory, LaboratoryWorkOrder
from app.purchasing.material_models import MaterialRequest, MaterialRequestEvent
from app.purchasing.material_schemas import MaterialRequestOutput
from app.purchasing.numbering import next_purchasing_code

STATUS_TRANSITIONS: dict[str, set[str]] = {
    "awaiting_approval": {"approved", "rejected", "cancelled"},
    "approved": {"purchasing", "cancelled"},
    "rejected": {"awaiting_approval", "cancelled"},
    "purchasing": {"purchased", "cancelled"},
    "purchased": {"in_transit", "received", "cancelled"},
    "in_transit": {"received", "cancelled"},
    "received": {"delivered_to_lab"},
    "delivered_to_lab": set(),
    "cancelled": set(),
}

# Somente uma compra efetivamente realizada (e seus estados posteriores)
# compõe o custo de material da O.S. Solicitações em aprovação/compra não são custo.
MATERIAL_COST_STATUSES = {"purchased", "in_transit", "received", "delivered_to_lab"}


async def next_material_request_code(db: AsyncSession) -> str:
    return await next_purchasing_code(db, MaterialRequest.code, "SC")


def validate_transition(previous: str, target: str) -> None:
    if previous == target:
        return
    if target not in STATUS_TRANSITIONS.get(previous, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Transição de '{previous}' para '{target}' não permitida.",
        )


def apply_status_timestamps(request: MaterialRequest, previous: str, target: str, user_id: int) -> None:
    now = datetime.now(UTC)
    if target == "approved" and previous != "approved":
        request.approved_by = user_id
        request.approved_at = now
    if target == "purchased" and previous != "purchased":
        request.purchased_at = now
    if target == "received" and previous != "received":
        request.received_at = now
    request.updated_by = user_id


def event(
    request: MaterialRequest,
    *,
    user_id: int,
    event_type: str,
    previous: str | None,
    target: str | None,
    note: str | None = None,
) -> MaterialRequestEvent:
    return MaterialRequestEvent(
        material_request_id=request.id,
        event_type=event_type,
        previous_status=previous,
        new_status=target,
        note=note,
        user_id=user_id,
    )


def material_request_total(request: MaterialRequest) -> Decimal:
    return Decimal(request.unit_cost or 0) * Decimal(request.quantity or 0)


def record_parts_status(db, order, target, note, user_id):
    if order.status == target:
        return
    db.add(LaboratoryStatusHistory(work_order_id=order.id, previous_status=order.status,
                                   new_status=target, note=note, user_id=user_id))
    order.status = target
    order.version += 1


async def sync_parts_status(db, request, user_id):
    if request.work_order_id is None:
        return
    await db.flush()
    order = await db.scalar(select(LaboratoryWorkOrder).where(
        LaboratoryWorkOrder.id == request.work_order_id,
    ).with_for_update(of=LaboratoryWorkOrder).execution_options(populate_existing=True))
    if not order or order.is_inactive or order.is_cancelled:
        return
    if request.status == "approved":
        if order.status not in {"completed", "awaiting_pickup", "delivered", "invoiced", "cancelled", "no_repair"}:
            record_parts_status(db, order, "awaiting_parts", f"Compra de peça autorizada em {request.code}.", user_id)
    elif order.status == "awaiting_parts":
        statuses = set((await db.scalars(select(MaterialRequest.status).where(
            MaterialRequest.work_order_id == order.id,
            MaterialRequest.status.notin_(("awaiting_approval", "cancelled", "rejected")),
        ))).all())
        if statuses and statuses <= {"received", "delivered_to_lab"}:
            record_parts_status(db, order, "awaiting_repair", "Todas as peças solicitadas foram recebidas.", user_id)


async def recalculate_work_order_parts_cost(db: AsyncSession, work_order_id: int | None) -> Decimal | None:
    """Recalcula ``parts_cost`` pela fonte canônica: solicitações compradas.

    A agregação é idempotente: editar uma solicitação, avançar status ou repetir
    a mesma operação nunca acumula o custo duas vezes. Solicitações ainda não
    compradas não entram na soma; cancelamentos deixam de compor o total.
    """
    if work_order_id is None:
        return None

    # A sessão usa autoflush=False: uma soma antes deste flush enxergava o
    # status/custo anterior e deixava a O.S. defasada após salvar a compra.
    await db.flush()

    # Serializa recalculos concorrentes: compras e estoque convergem no mesmo
    # campo canônico sem o último writer apagar custos já confirmados.
    work_order = await db.scalar(
        select(LaboratoryWorkOrder)
        .where(LaboratoryWorkOrder.id == work_order_id)
        .with_for_update(of=LaboratoryWorkOrder)
        .execution_options(populate_existing=True)
    )
    if work_order is None:
        return None

    # A solicitação recebida em estoque deixa de ser custo direto da OS;
    # somente a retirada física (InventoryMovement.issue) contabiliza a peça.
    from app.inventory.models import InventoryMovement
    stocked_request = exists(select(InventoryMovement.id).where(
        InventoryMovement.material_request_id == MaterialRequest.id,
        InventoryMovement.kind == "receipt",
    ))
    total = await db.scalar(
        select(
            func.coalesce(
                func.sum(MaterialRequest.unit_cost * MaterialRequest.quantity),
                Decimal("0"),
            )
        ).where(
            MaterialRequest.work_order_id == work_order_id,
            MaterialRequest.status.in_(MATERIAL_COST_STATUSES),
            MaterialRequest.unit_cost.is_not(None),
            ~stocked_request,
        )
    )
    from app.inventory.service import consumed_cost
    value = (Decimal(total or 0) + await consumed_cost(db, work_order_id)).quantize(Decimal("0.01"))
    work_order.parts_cost = value
    return value


async def output_rows(
    db: AsyncSession,
    requests: list[MaterialRequest],
    *,
    include_sensitive_values: bool = True,
) -> list[MaterialRequestOutput]:
    if not requests:
        return []
    work_order_ids = {item.work_order_id for item in requests if item.work_order_id is not None}
    user_ids = {item.requester_user_id for item in requests}
    orders = {
        item.id: item
        for item in (
            await db.scalars(
                select(LaboratoryWorkOrder).where(LaboratoryWorkOrder.id.in_(work_order_ids))
            )
        ).all()
    } if work_order_ids else {}
    users = {
        item.id: item.name
        for item in (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
    }
    result: list[MaterialRequestOutput] = []
    for item in requests:
        order = orders.get(item.work_order_id)
        result.append(MaterialRequestOutput(
            id=item.id,
            code=item.code,
            company_code=item.company_code,
            work_order_id=item.work_order_id,
            work_order_number=order.number if order else None,
            equipment_id=item.equipment_id,
            equipment_serial=order.equipment_serial if order else None,
            customer_name=order.customer_name if order else None,
            source_type=item.source_type,
            requester_user_id=item.requester_user_id,
            requester_name=users.get(item.requester_user_id, "Usuário"),
            item_name=item.item_name,
            quantity=item.quantity,
            inventory_destination=item.inventory_destination,
            inventory_item_id=item.inventory_item_id,
            inventory_name=item.inventory_name,
            inventory_mode=item.inventory_mode,
            inventory_serial=item.inventory_serial,
            inventory_category=item.inventory_category,
            inventory_format_id=item.inventory_format_id,
            inventory_details=item.inventory_details,
            priority=item.priority,
            technical_note=item.technical_note,
            suggested_link=item.suggested_link,
            status=item.status,
            supplier_name=item.supplier_name,
            purchase_reference=item.purchase_reference,
            purchase_link=item.purchase_link,
            tracking_code=item.tracking_code,
            unit_cost=item.unit_cost if include_sensitive_values else None,
            expected_delivery_date=item.expected_delivery_date,
            purchased_at=item.purchased_at,
            received_at=item.received_at,
            approved_by=item.approved_by,
            approved_at=item.approved_at,
            created_at=item.created_at,
            updated_at=item.updated_at,
        ))
    return result
