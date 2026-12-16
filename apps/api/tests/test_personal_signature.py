from base64 import b64encode
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from app.core.mail_signature import MailSignature, read_signature, save_signature
from app.core.quote_smtp import DEFAULT_BODY, FOLLOW_UP_BODY, compose


@pytest.mark.parametrize("template", [DEFAULT_BODY, FOLLOW_UP_BODY])
@pytest.mark.parametrize("mode", ["text", "image"])
def test_personal_signature_inline(tmp_path, mode, template):
    stream = BytesIO()
    Image.new("RGB", (12, 8)).save(stream, "PNG")
    signature = MailSignature(mode=mode, name="Ana & Bia", role="Atendimento",
                              company="Empresa", phone="1234",
                              image="data:image/png;base64," + b64encode(stream.getvalue()).decode())
    save_signature(tmp_path, 1, "a", signature)
    assert read_signature(tmp_path, 1, "a") == signature
    assert read_signature(tmp_path, 2, "a").mode == "default"
    assert read_signature(tmp_path, 1, "b").mode == "default"
    settings = SimpleNamespace(smtp_from="a@example.com", smtp_host="smtp.example.com",
                               smtp_port=587, smtp_security="starttls", smtp_username="",
                               smtp_password="", smtp_timezone="UTC", smtp_logo_directory="")
    msg = compose(settings, SimpleNamespace(name="Ana", email="a@example.com"), "123", "a",
                  ["b@example.com"], b"pdf", template, signature=signature)
    assert [p.get_content_type() for p in msg.iter_attachments()] == ["application/pdf"]
    image, = [p for p in msg.walk() if p.get_content_maintype() == "image"]
    assert image.get_content_disposition() == "inline"
    html = msg.get_body(preferencelist=("html",)).get_content()
    assert "cid:" + image["Content-ID"][1:-1] in html
    assert ("<strong>Ana &amp; Bia</strong>" in html) == (mode == "text")
