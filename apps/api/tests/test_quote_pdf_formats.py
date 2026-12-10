from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.laboratory import router as lab


@pytest.mark.asyncio
@pytest.mark.parametrize("layout", ["artistic", "simple"])
async def test_one_issue_preserves_both_downloads(monkeypatch, layout):
    quote = SimpleNamespace(id=1, work_order_id=2, revision=1, emitted_at=None,
                            technical_report="Laudo", company_snapshot="{}", photos=[], issued_customer_id=None)
    order = SimpleNamespace(id=2, number="OS-1", customer_id=None, equipment=object(), version=1)
    user = SimpleNamespace(name="Ana", id=4)
    db = AsyncMock()
    db.get.return_value = quote
    monkeypatch.setattr(lab, "_quote_for_write_or_404", AsyncMock(return_value=quote))
    monkeypatch.setattr(lab, "_work_order_or_404", AsyncMock(return_value=order))
    monkeypatch.setattr(lab, "_require_quote_permission", lambda _: None)
    monkeypatch.setattr(lab, "work_order_activity", AsyncMock())
    render = Mock(side_effect=lambda *args, simple=False: b"simple" if simple else b"artistic")
    monkeypatch.setattr(lab, "quote_pdf", render)

    draft = await lab.quote_pdf_endpoint(1, True, user, db, layout)
    assert draft.body == layout.encode()
    db.commit.assert_not_awaited()

    issued = await lab.emit_quote_pdf(1, user, db, layout)
    assert issued.body == layout.encode()
    assert quote.issued_pdf == b"artistic"
    assert quote.issued_simple_pdf == b"simple"
    assert order.version == 2
    render.reset_mock()
    db.scalar.side_effect = [quote.issued_simple_pdf, quote.issued_pdf]
    internal = await lab.quote_pdf_endpoint(1, True, user, db, "simple")
    client = await lab.quote_pdf_endpoint(1, True, user, db, "artistic")
    assert (internal.body, client.body) == (b"simple", b"artistic")
    assert "simplificado" in internal.headers["content-disposition"]
    render.assert_not_called()
    db.commit.assert_awaited_once()
