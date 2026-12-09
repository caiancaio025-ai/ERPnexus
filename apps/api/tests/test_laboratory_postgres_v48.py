"""Gravação HTTP concorrente em PostgreSQL real (banco descartável de testes)."""

import asyncio
from datetime import datetime
from uuid import uuid4

import pytest


async def new_work_order(client, *, serial=None):
    response = await client.post("/laboratory/work-orders", json={
        "company_code": "universo_eletronica", "customer_name": f"Cliente teste {uuid4().hex[:8]}",
        "reported_defect": "Diagnóstico inicial", "manufacturer": "WEG", "model": "CFW11",
        "serial_number": serial, "entry_invoice": "123456", "parts_cost": "20.00",
    })
    assert response.status_code == 201, response.text
    return response.json()


def quote_payload(value="200.00"):
    return {
        "technical_report": "Laudo técnico confirmado", "payment_terms": "PIX",
        "return_condition": "Devolução", "consumer_clause": "Garantia",
        "supply_clause": "Prazo acordado", "estimate_clause": "Estimativa",
        "items": [{"description": "Manutenção", "quantity": "1.000", "unit_value": value}],
    }


@pytest.mark.asyncio
async def test_concurrent_os_patches_keep_one_winner_and_one_conflict(postgres_client):
    client = postgres_client
    order = await new_work_order(client)
    responses = await asyncio.gather(*[
        client.patch(f"/laboratory/work-orders/{order['id']}", json={
            "version": order["version"], "internal_notes": note,
        }) for note in ("Edição A", "Edição B")
    ])
    assert sorted(response.status_code for response in responses) == [200, 409], [r.text for r in responses]
    saved = next(response.json() for response in responses if response.status_code == 200)
    current = await client.get(f"/laboratory/work-orders/{order['id']}")
    assert current.status_code == 200, current.text
    stored = current.json()
    assert stored["version"] == order["version"] + 1
    assert stored["internal_notes"] == saved["internal_notes"]
    assert stored["entry_invoice"] == "123456" and stored["manufacturer"] == "WEG"
    assert stored["parts_cost"] == "20.00"
    assert datetime.fromisoformat(saved["updated_at"]) >= datetime.fromisoformat(order["updated_at"])


@pytest.mark.asyncio
async def test_parallel_os_creation_has_unique_numbers_and_one_shared_equipment(postgres_client):
    serial = f"V48-{uuid4().hex}"
    orders = await asyncio.gather(*[new_work_order(postgres_client, serial=serial) for _ in range(6)])
    assert len({row["id"] for row in orders}) == 6
    assert len({row["number"] for row in orders}) == 6
    assert len({row["equipment_id"] for row in orders}) == 1
    assert all(row["equipment_serial"] == serial for row in orders)


@pytest.mark.asyncio
async def test_serial_correction_does_not_rekey_equipment_shared_with_other_os(postgres_client):
    client = postgres_client
    original_serial = f"V48-{uuid4().hex}"
    first = await new_work_order(client, serial=original_serial)
    second = await new_work_order(client, serial=original_serial)
    assert first["equipment_id"] == second["equipment_id"]
    changed = await client.patch(f"/laboratory/work-orders/{first['id']}", json={
        "version": first["version"], "serial_number": f"NOVO-{uuid4().hex}",
    })
    assert changed.status_code == 200, changed.text
    assert changed.json()["equipment_id"] != second["equipment_id"]
    original = await new_work_order(client, serial=original_serial)
    assert original["equipment_id"] == second["equipment_id"]
    stored_second = (await client.get(f"/laboratory/work-orders/{second['id']}")).json()
    assert stored_second["equipment_serial"] == original_serial


@pytest.mark.asyncio
async def test_status_change_and_patch_cannot_both_use_same_os_version(postgres_client):
    client = postgres_client
    order = await new_work_order(client)
    patch, status = await asyncio.gather(
        client.patch(f"/laboratory/work-orders/{order['id']}", json={"version": order["version"], "reported_defect": "Novo laudo"}),
        client.post(f"/laboratory/work-orders/{order['id']}/status", json={"version": order["version"], "status": "in_repair"}),
    )
    assert sorted([patch.status_code, status.status_code]) == [200, 409], [patch.text, status.text]
    current = (await client.get(f"/laboratory/work-orders/{order['id']}")).json()
    if patch.status_code == 200:
        assert current["reported_defect"] == "Novo laudo" and current["status"] == "received"
    else:
        assert current["reported_defect"] == "Diagnóstico inicial" and current["status"] == "in_repair"
    assert current["version"] == order["version"] + 1


@pytest.mark.asyncio
async def test_quote_edit_and_emit_are_serialized_and_revisions_reuse_draft(postgres_client):
    client = postgres_client
    order = await new_work_order(client)
    response = await client.post(f"/laboratory/work-orders/{order['id']}/quotes", json=quote_payload())
    assert response.status_code == 201, response.text
    quote = response.json()
    edit, emission = await asyncio.gather(
        client.put(f"/laboratory/quotes/{quote['id']}", json=quote_payload("300.00")),
        client.post(f"/laboratory/quotes/{quote['id']}/emit"),
    )
    assert emission.status_code == 200 and emission.content.startswith(b"%PDF-"), emission.text[:300]
    assert edit.status_code in {200, 409}, edit.text
    rows = (await client.get(f"/laboratory/work-orders/{order['id']}/quotes")).json()
    issued = next(row for row in rows if row["id"] == quote["id"])
    assert issued["status"] == "emitted"
    assert issued["total"] == ("300.00" if edit.status_code == 200 else "200.00")
    revisions = await asyncio.gather(*[client.post(f"/laboratory/quotes/{quote['id']}/revisions") for _ in range(4)])
    assert all(row.status_code == 201 for row in revisions), [row.text for row in revisions]
    assert {row.json()["revision"] for row in revisions} == {2}
    assert len({row.json()["id"] for row in revisions}) == 1
    updated = (await client.get(f"/laboratory/work-orders/{order['id']}")).json()
    assert "quote_sent" not in updated["substatuses"]
    assert updated["version"] == order["version"] + 1


@pytest.mark.asyncio
async def test_parallel_commercial_revisions_reuse_next_family_revision(postgres_client):
    client = postgres_client
    customer = await client.post("/laboratory/customers", json={
        "company_code": "universo_eletronica", "legal_name": f"Cliente comercial {uuid4().hex[:8]}",
    })
    assert customer.status_code == 201, customer.text
    response = await client.post("/commercial/quotes", json={
        "quote_type": "sale", "company_code": "universo_eletronica", "customer_id": customer.json()["id"],
        "items": [{"description": "Inversor", "unit_price": 1500, "quantity": 1}],
    })
    assert response.status_code == 201, response.text
    original = response.json()
    response = await client.post(f"/commercial/quotes/{original['id']}/issue")
    assert response.status_code == 200, response.text
    revisions = await asyncio.gather(*[client.post(f"/commercial/quotes/{original['id']}/revision") for _ in range(4)])
    assert all(row.status_code == 201 for row in revisions), [row.text for row in revisions]
    assert {row.json()["revision"] for row in revisions} == {2}
    assert len({row.json()["id"] for row in revisions}) == 1
    second_id = revisions[0].json()["id"]
    assert (await client.post(f"/commercial/quotes/{second_id}/issue")).status_code == 200
    third = await client.post(f"/commercial/quotes/{original['id']}/revision")
    assert third.status_code == 201, third.text
    assert third.json()["revision"] == 3



@pytest.mark.asyncio
async def test_quote_email_requires_issue_and_records_only_selected_recipients(postgres_client, monkeypatch):
    from app import quote_email

    client = postgres_client
    company = "universo_eletronica"
    customer = (await client.post("/laboratory/customers", json={
        "company_code": company, "legal_name": f"Cliente SMTP {uuid4().hex[:8]}",
        "email": "compras@example.test",
    })).json()
    response = await client.post(f"/customers/{customer['id']}/contacts", json={
        "name": "Manutenção", "email": "manutencao@example.test",
    })
    assert response.status_code == 201, response.text
    order = (await client.post("/laboratory/work-orders", json={
        "company_code": company, "customer_id": customer["id"], "customer_name": customer["legal_name"],
        "reported_defect": "Teste do orçamento por e-mail",
    })).json()
    quotes_url = f"/laboratory/work-orders/{order['id']}/quotes"
    quote = (await client.post(quotes_url, json=quote_payload())).json()
    url = f"/laboratory/quotes/{quote['id']}"
    selection = {"recipients": ["manutencao@example.test"]}
    assert (await client.post(url + "/email", json=selection)).status_code == 409
    issued = await client.post(url + "/emit")
    assert issued.status_code == 200
    assert (await client.get(quotes_url)).json()[0]["emailed_at"] is None
    assert (await client.post(url + "/email", json={"recipients": ["outro@example.test"]})).status_code == 422
    monkeypatch.setattr(quote_email.settings, "smtp_host", "localhost")
    monkeypatch.setattr(quote_email.settings, "smtp_from", "erp@example.test")
    sent = []

    def accept(settings, message, recipients):
        assert recipients == selection["recipients"]
        assert next(message.iter_attachments()).get_payload(decode=True) == issued.content
        sent.append(message)
        return dict.fromkeys(recipients, "accepted")

    monkeypatch.setattr(quote_email, "transmit", accept)
    first = await client.post(url + "/email", json=selection)
    assert first.status_code == 200, first.text
    assert [(row["email"], row["status"]) for row in first.json()["history"]] == [
        ("manutencao@example.test", "accepted")]
    assert (await client.post(url + "/email", json=selection)).status_code == 200
    assert len(sent) == 1
    assert (await client.get(quotes_url)).json()[0]["emailed_at"]
    assert "quote_sent" in (await client.get(f"/laboratory/work-orders/{order['id']}")).json()["substatuses"]



@pytest.mark.asyncio
async def test_os_filters_combine_custom_status_and_active_substatus(postgres_client):
    client = postgres_client
    codes = {}
    for kind in ("status", "substatus"):
        response = await client.post("/laboratory/workflow-options", json={
            "kind": kind, "label": f"Conferência {uuid4().hex[:8]}", "sort_order": 80,
        })
        assert response.status_code == 201, response.text
        codes[kind] = response.json()["code"]
    order = await new_work_order(client)
    url = f"/laboratory/work-orders/{order['id']}"
    moved = await client.post(url + "/status", json={"version": order["version"], "status": codes["status"]})
    assert moved.status_code == 200, moved.text
    flag_url = url + "/substatuses/" + codes["substatus"]
    body = {"version": moved.json()["version"], "active": True}
    flagged = await client.post(flag_url, json=body)
    assert flagged.status_code == 200, flagged.text
    filters = {"status": codes["status"], "substatus": codes["substatus"], "search": order["number"]}
    found = await client.get("/laboratory/work-orders", params=filters)
    assert found.status_code == 200 and [r["id"] for r in found.json()["items"]] == [order["id"]]
    removed = await client.post(flag_url, json={"version": flagged.json()["version"], "active": False})
    assert removed.status_code == 200, removed.text
    assert (await client.get("/laboratory/work-orders", params=filters)).json()["total"] == 0



@pytest.mark.asyncio
async def test_frozen_quote_without_customer_cannot_be_sent_after_linking(postgres_client):
    client = postgres_client
    order = await new_work_order(client)
    order_url = f"/laboratory/work-orders/{order['id']}"
    draft = await client.post(order_url + "/quotes", json=quote_payload())
    assert draft.status_code == 201, draft.text
    quote_url = f"/laboratory/quotes/{draft.json()['id']}"
    assert (await client.post(quote_url + "/emit")).status_code == 200
    customer = await client.post("/laboratory/customers", json={
        "company_code": order["company_code"], "legal_name": "Cliente vinculado posteriormente",
        "email": "compras@example.test",
    })
    assert customer.status_code == 201, customer.text
    version = (await client.get(order_url)).json()["version"]
    linked = await client.patch(order_url, json={"version": version, "customer_id": customer.json()["id"],
                                                "customer_name": customer.json()["legal_name"]})
    assert linked.status_code == 200, linked.text
    send = await client.post(quote_url + "/email", json={"recipients": ["compras@example.test"]})
    assert send.status_code == 409 and "nova revisão" in send.json()["detail"]
