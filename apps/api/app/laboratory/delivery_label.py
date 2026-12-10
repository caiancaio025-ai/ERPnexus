from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


DELIVERY_STATUSES = {"no_repair": "SEM CONSERTO", "awaiting_pickup": "LIBERADO"}


def delivery_invoices(order):
    entries = [order.entry_invoice, order.entry_invoice_2, order.entry_invoice_3]
    exits = [order.exit_invoice, order.exit_invoice_2, order.exit_invoice_3]
    # Na garantia, somente o par do ciclo atual identifica esta entrega.
    for index in (3, 2, 1):
        entry = getattr(order, f"warranty_entry_invoice_{index}")
        outgoing = getattr(order, f"warranty_exit_invoice_{index}")
        if entry or outgoing:
            entries, exits = [entry], [outgoing]
            break

    def numbers(values):
        return list(dict.fromkeys(v.strip() for v in values if v and v.strip()))

    def without_invoice(value):
        return value.upper().replace("/", "").replace(" ", "") in {"SNF", "SEMNF", "SEMNOTAFISCAL"}

    entries = numbers(entries)
    exits = [v for v in numbers(exits) if not without_invoice(v)]
    if not entries:
        raise ValueError("Informe a NF de entrada ou SNF na OS para gerar a etiqueta.")
    if any(not without_invoice(v) and not any(c.isdigit() for c in v) for v in entries):
        raise ValueError("Informe um número de NF de entrada ou SNF.")
    if any(not any(c.isdigit() for c in v) for v in exits):
        raise ValueError("Confira o número da NF de saída.")
    if any(not without_invoice(v) for v in entries) and not exits:
        raise ValueError("Informe a NF de saída da entrega na OS. Há uma NF de entrada registrada.")
    return ", ".join(entries), ", ".join(exits)


def delivery_label_pdf(legal_name, trade_name, number, status, entry, outgoing, requester):
    size = 40 * mm
    edge = 1.5 * mm
    width = size - 2 * edge
    logo_width, logo_height = 6 * mm, 8 * mm
    customer_width = width - logo_width - 2 * mm
    name = legal_name or trade_name or ""
    if trade_name and stringWidth(name, "Helvetica-Bold", 9) > customer_width:
        name = trade_name
    buf = BytesIO()
    canvas = Canvas(buf, pagesize=(size, size))
    canvas.setTitle(f"Entrega - {number}")
    canvas.drawImage(str(Path(__file__).with_name("assets") / "universo_entrega.png"),
                     edge, size - edge - logo_height, logo_width, logo_height,
                     preserveAspectRatio=True, mask="auto")

    def paragraph(value, font_size, bold, space):
        style = ParagraphStyle("label", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=font_size, leading=font_size * 1.02)
        block = Paragraph(escape(value), style)
        return block, block.wrap(space, size)[1]

    font_size = 9
    while True:
        header, h = paragraph(name, font_size, True, customer_width)
        if h <= logo_height:
            break
        font_size *= .94
    header.drawOn(canvas, size-edge-customer_width, size-edge-(logo_height+h)/2)
    top = size-edge-logo_height-2
    canvas.setLineWidth(.6)
    canvas.line(edge, top, size-edge, top)
    order = number if number.upper().startswith("OS") else f"OS {number}"
    rows = [(order, 17, True), (f"Status - {DELIVERY_STATUSES[status]}", 9, True),
            ("NF DE ENTRADA", 6.5, False), (entry, 15, True),
            ("NF DE SAÍDA", 6.5, False), (outgoing or "SNF", 20, True)]
    if requester:
        rows.append((f"Solicitante: {requester}", 8, False))
    scale = 1
    while True:
        blocks = [paragraph(v, pts * scale, bold, width) for v, pts, bold in rows]
        gap = 1.5 * scale
        if sum(h + gap for _, h in blocks) <= top-edge-2:
            break
        scale *= .96
    y = top-2
    for block, h in blocks:
        y -= h
        block.drawOn(canvas, edge, y)
        y -= gap
    canvas.showPage()
    canvas.save()
    return buf.getvalue()
