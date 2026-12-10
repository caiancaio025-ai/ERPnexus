"""Orçamento compacto da OS, com campos delimitados para impressão em A4."""
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.laboratory.quote_pdf import ASSET_DIR, _effective_validity_days, _entry_invoice_text, _safe, money, service_topics


def simple_quote_pdf(order, equipment, quote, customer, photos, company, issued_at):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=28, rightMargin=28,
                            topMargin=22, bottomMargin=28, title=f"Orçamento {order.number}")
    width = doc.width - 12  # Margens internas do frame do SimpleDocTemplate.
    body = ParagraphStyle("compact", fontName="Helvetica", fontSize=6.2, leading=7.3)
    center = ParagraphStyle("center", parent=body, alignment=TA_CENTER)
    right = ParagraphStyle("value", parent=body, alignment=TA_RIGHT)
    heading = ParagraphStyle("heading", parent=body, fontName="Helvetica-Bold", fontSize=8.4, leading=9.6)
    story = []

    def cell(value, style=body):
        return Paragraph(_safe(value).replace("\n", "<br/>"), style)

    def field(label, value):
        return Paragraph(f"<b>{label}:</b> {_safe(value)}", body)

    def grid(rows, fractions=(1,), *, repeat=0, spans=(), align="LEFT"):
        table = Table(rows, colWidths=[width*f for f in fractions], repeatRows=repeat,
                      hAlign=align, splitInRow=1)
        table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), .48, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 1.1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.1),
            *[("SPAN", a, b) for a, b in spans],
        ]))
        return table

    def section(title):
        story.append(Spacer(1, 3))
        table = grid([[cell(title, heading)]])
        table.keepWithNext = True
        story.append(table)

    date = (issued_at or quote.emitted_at or quote.updated_at).strftime("%d/%m/%Y")
    validity = f"{_effective_validity_days(quote)} dias"
    issuer = company or {}
    company_block = []
    if issuer.get("company_code") == "universo_eletronica" or getattr(order, "company_code", "") == "universo_eletronica":
        company_block.append(Image(str(ASSET_DIR / "universo_horizontal.png"), width=110, height=45.6))
    company_block.append(Paragraph(
        f"<b>{_safe(issuer.get('legal_name') or issuer.get('trade_name'))}</b><br/>"
        f"CNPJ: {_safe(issuer.get('document'))} &nbsp; I.E.: {_safe(issuer.get('state_registration'))}<br/>"
        f"Fone: {_safe(issuer.get('phone'))}<br/>{_safe(issuer.get('email'))}", center))
    identity = [Paragraph("<b>ORÇAMENTO PRÉVIO E ESTIMATIVO</b><br/>Documento Auxiliar de Proposta Técnica e Comercial", center),
                Spacer(1, 2), Paragraph(f"<b>Nº {_safe(order.number)}</b>",
                    ParagraphStyle("os", parent=center, fontSize=13, leading=15))]
    metadata = Paragraph(f"<b>CÓDIGO DE PRESTAÇÃO DE SERVIÇO</b><br/>{_safe(quote.service_code)}"
                         f"<br/><br/><b>EMISSÃO</b><br/>{date}<br/><br/><b>VALIDADE</b><br/>{validity}", center)
    header = grid([[company_block, identity, metadata]], (.398, .322, .28))
    header.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "CENTER")]))
    story += [header, Spacer(1, 4)]
    model = " ".join(str(part) for part in (equipment.manufacturer, equipment.model) if part)
    story.append(grid([
        [cell("DADOS DO CLIENTE"), "", cell("DADOS DO EQUIPAMENTO"), ""],
        [field("Cliente", customer.legal_name if customer else order.customer_name),
         field("CNPJ/CPF", customer.document if customer else None),
         field("Equipamento", equipment.equipment_type), field("Modelo", model)],
        [field("Contato", (customer.phone or customer.email) if customer else None), "",
         field("Potência/Corrente", equipment.power or getattr(equipment, "current", None)), field("Tensão", equipment.voltage)],
        [field("Data de Entrada", order.opened_at.strftime("%d/%m/%Y") if order.opened_at else None),
         field("NF de Entrada", _entry_invoice_text(order)), field("Emissão", date), field("Validade", validity)],
    ], (.25, .25, .25, .25), spans=[((0, 0), (1, 0)), ((2, 0), (3, 0)), ((0, 2), (1, 2))]))
    for title, value in [("DEFEITO INFORMADO PELO CLIENTE", order.reported_defect),
                         ("DIAGNÓSTICO TÉCNICO / LAUDO", quote.technical_report)]:
        section(title)
        lines = [line for line in (value or "").splitlines() if line.strip()]
        paragraphs = []
        for line in lines:
            if paragraphs:
                paragraphs.append(Spacer(1, 3))
            paragraphs.append(cell(line))
        story.append(grid([[paragraphs or cell(None)]]))
    section("SERVIÇO A REALIZAR")
    rows = [[cell(f"{index:02}"), cell(topic)]
            for index, topic in enumerate(service_topics(quote.services_description), 1)]
    story.append(grid(rows, (.05, .95)) if rows else grid([[cell(None)]]))
    section("SERVIÇOS E COMPONENTES")
    items = [[cell(x) for x in ("DESCRIÇÃO DO PRODUTO / SERVIÇO", "QUANT.", "UNITÁRIO", "TOTAL")]]
    for item in quote.items:
        qty, unit = Decimal(item.quantity), Decimal(item.unit_value)
        items.append([cell(item.description), cell(f"{qty:.3f}".replace(".", ","), right),
                      cell(money(unit), right), cell(money(qty*unit), right)])
    story.append(grid(items, (.63, .10, .135, .135), repeat=1))
    story.append(Spacer(1, 5))
    discount = Decimal(quote.subtotal) - Decimal(quote.total)
    story.append(grid([[cell("Subtotal"), cell(money(quote.subtotal), right)],
                       [cell("Desconto"), cell(money(discount), right)],
                       [cell("TOTAL DO ORÇAMENTO", heading), Paragraph(money(quote.total), ParagraphStyle("total", parent=heading, alignment=TA_RIGHT, fontSize=11.6, leading=13))]],
                      (.28, .18), align="RIGHT"))
    section("CONDIÇÕES COMERCIAIS")
    story.append(grid([[cell(x) for x in ("Prazo de execução", "Prazo de faturamento", "Garantia", "Validade")],
                       [cell(x, center) for x in (f"{quote.delivery_days} dias", quote.billing_terms or f"{quote.billing_days} dias",
                         quote.warranty_terms or f"{quote.warranty_months} meses", validity)]], (.25,)*4))
    story.append(grid([[field("FORMAS DE PAGAMENTO", quote.payment_terms)], [cell(quote.return_condition)]]))
    section("TERMOS E CONDIÇÕES DA PROPOSTA")
    clauses = [("Garantia legal / Código de Defesa do Consumidor", quote.consumer_clause),
               ("Prazo, insumos e fornecedores", quote.supply_clause),
               ("Natureza prévia e estimativa do orçamento", quote.estimate_clause)]
    terms = []
    for label, value in clauses:
        if terms:
            terms.append(Spacer(1, 4))
        terms.append(field(label, value))
    story.append(grid([[terms]]))
    if photos:
        story.append(PageBreak())
        section("REGISTRO FOTOGRÁFICO")
        for index, (path, caption) in enumerate(photos, 1):
            image = Image(str(path))
            image._restrictSize(width, 100*mm)
            story.append(KeepTogether([cell(f"Foto {index:02}" + (f" — {caption}" if caption else "")),
                                       image, Spacer(1, 5)]))

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 6)
        canvas.drawRightString(A4[0]-22, 15, f"Página {doc.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
