from io import BytesIO

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from app.commercial.quote_pdf import branded_quote_copy


def test_rebrand_archived_quote_preserves_business_data():
    source = BytesIO()
    canvas = Canvas(source, pageCompression=1)
    old_name = "NEXUS" + " Enterprise"
    canvas.setAuthor(old_name)
    for number in (1, 2):
        canvas.drawString(20, 700, old_name.upper())
        canvas.drawString(20, 675, "Cliente A - R$ 1.234,56")
        canvas.drawString(20, 650, "Este documento foi gerado eletronicamente pelo " + old_name + ".")
        canvas.drawString(20, 40, old_name.upper() + f" · ORC-42 / {number}")
        canvas.showPage()
    canvas.save()
    original = source.getvalue()
    updated = branded_quote_copy(original)
    assert PdfReader(BytesIO(original)).metadata.author == old_name
    reader = PdfReader(BytesIO(updated))
    assert reader.metadata.author == "Sentico"
    assert len(reader.pages) == 2
    for number, page in enumerate(reader.pages, 1):
        text = page.extract_text()
        assert text.count("Sentico") == 3
        assert "Cliente A - R$ 1.234,56" in text
        assert f"ORC-42 / {number}" in text
    assert branded_quote_copy(updated) == updated
