from decimal import Decimal

from sqlalchemy import select

from app.laboratory import router as lab
from app.laboratory.models import LaboratoryStatusHistory, LaboratoryTechnician
from app.laboratory.schemas import ConfirmAnalysisInput, StatusChangeInput, WorkOrderUpdate
from app.laboratory.service import list_work_orders_page
from app.purchasing import router as purchases
from app.purchasing.material_schemas import MaterialRequestCreate, MaterialRequestUpdate
from test_purchasing_save_reliability_v48 import context, material, order_payload  # noqa: F401


async def test_pending_until_last_physical_receipt(context):
    db, user, _, order = context
    order.status = "approved"
    await db.commit()
    requests = []
    for name in ["Resistor 1k", "Capacitor"]:
        previous_status = order.status
        request = await lab.create_material_request_for_work_order(order.id, MaterialRequestCreate(
            item_name=name, quantity=2, inventory_destination="new", inventory_mode="bulk",
            inventory_category="componentes", inventory_name=name,
        ), user, db)
        assert order.status == previous_status
        requests.append(request)
        for status in ["approved", "purchasing", "purchased"]:
            await purchases.update_material_request(request.id, MaterialRequestUpdate(
                status=status, unit_cost=Decimal("2.50"),
            ), user, db)
        assert order.status == "approved"
        assert "awaiting_parts" in lab._active_substatus_codes(order)
    for index, request in enumerate(requests):
        await purchases.update_material_request(request.id, MaterialRequestUpdate(status="received"), user, db)
        assert order.status == "approved"
        assert lab._active_substatus_codes(order) == ["awaiting_parts" if index == 0 else "awaiting_repair"]
    await purchases.update_material_request(request.id, MaterialRequestUpdate(status="received"), user, db)
    assert list(await db.scalars(select(LaboratoryStatusHistory.new_status).where(
        LaboratoryStatusHistory.work_order_id == order.id,
    ).order_by(LaboratoryStatusHistory.id))) == []


async def test_analysis_to_quote_then_buyer_authorization(context):
    import pytest
    from fastapi import HTTPException
    db, user, _, order = context
    await lab.confirm_analysis(order.id, ConfirmAnalysisInput(
        description="Trocar capacitor", suggested_part_value="10.50", complete=True,
    ), user, db)
    assert order.status == "in_analysis"
    assert lab._active_substatus_codes(order) == ["awaiting_quote"]
    assert order.suggested_part_value == Decimal("10.50")
    pending = await lab.create_material_request_for_work_order(order.id, MaterialRequestCreate(
        item_name="Capacitor", quantity=1, inventory_destination="new", inventory_mode="bulk",
        inventory_name="Capacitor", inventory_category="componentes",
    ), user, db)
    assert order.status == "in_analysis"
    assert lab._active_substatus_codes(order) == ["awaiting_quote"]
    with pytest.raises(HTTPException) as error:
        await lab.change_status(order.id, StatusChangeInput(status="awaiting_parts", version=order.version), user, db)
    assert error.value.status_code == 422
    await purchases.update_material_request(pending.id, MaterialRequestUpdate(status="approved"), user, db)
    assert order.status == "in_analysis"
    lab.quote_issued(db, order, user.id)
    assert order.status == "awaiting_approval"
    assert lab._active_substatus_codes(order) == ["quote_ready"]
    order.status = "approved"
    await lab.stage_flags(db, order, user.id)
    assert lab._active_substatus_codes(order) == ["awaiting_parts"]
    await db.commit()
    assert list(await db.scalars(select(LaboratoryStatusHistory.new_status).where(
        LaboratoryStatusHistory.work_order_id == order.id,
    ).order_by(LaboratoryStatusHistory.id))) == ["in_analysis", "awaiting_approval"]


async def test_team_of_four_and_warranty_queue(context):
    db, user, _, order = context
    members = [LaboratoryTechnician(name=f"Técnico {i}", company_code=order.company_code,
               user_id=user.id if i == 3 else None, created_by=user.id) for i in range(4)]
    db.add_all(members)
    order.status = "warranty"
    await db.commit()
    saved = await lab.update_work_order(order.id, WorkOrderUpdate(version=order.version,
        assigned_technician_id=members[0].id, additional_technician_ids=[t.id for t in members[1:]]), user, db)
    assert saved.additional_technician_ids == [t.id for t in members[1:]]
    async def count(uid):
        return (await list_work_orders_page(db, page=1, page_size=10, responsible_user_id=uid))[1]
    assert await count(user.id) == 1
    assert await count(user.id + 1) == 0
    order.status = "delivered"
    await db.commit()
    assert await count(user.id) == 0


async def test_purchase_order_receipt_also_closes_linked_request(context):
    from app.inventory.models import InventoryMovement
    from app.purchasing.schemas import PurchaseUpdate
    db, user, supplier, order = context
    payload = order_payload(supplier.id)
    purchase = await purchases.create_order(payload, user, db)
    order.status = "approved"
    request = await material(db, user, order, status="purchased", unit_cost=Decimal("10.00"),
        purchase_reference=purchase.code, inventory_destination="new",
        inventory_name=purchase.inventory_name, inventory_mode="bulk")
    delivered = PurchaseUpdate(**{**payload.model_dump(), "status": "delivered"})
    for _ in range(2):
        await purchases.update_order(purchase.id, delivered, user, db)
    assert request.status == "received"
    assert order.status == "approved"
    assert lab._active_substatus_codes(order) == ["awaiting_repair"]
    movements = (await db.scalars(select(InventoryMovement).where(
        InventoryMovement.purchase_order_id == purchase.id))).all()
    assert len(movements) == 1 and movements[0].material_request_id == request.id


def test_team_migration_preserves_primary_technician():
    import importlib.util
    from pathlib import Path
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, inspect, text

    path = Path(__file__).resolve().parents[1] / "migrations/versions/20261209_01_laboratory_team.py"
    spec = importlib.util.spec_from_file_location("team_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with create_engine("sqlite://").begin() as conn:
        conn.execute(text("CREATE TABLE laboratory_technicians (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE laboratory_work_orders (id INTEGER PRIMARY KEY, assigned_technician_id INTEGER)"))
        conn.execute(text("INSERT INTO laboratory_technicians VALUES (4)"))
        conn.execute(text("INSERT INTO laboratory_work_orders VALUES (1,4)"))
        with Operations.context(MigrationContext.configure(conn)):
            migration.upgrade()
        assert inspect(conn).has_table("laboratory_work_order_team")
        assert conn.scalar(text("SELECT assigned_technician_id FROM laboratory_work_orders")) == 4
