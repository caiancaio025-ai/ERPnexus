from html import escape
from io import BytesIO

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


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


def delivery_label_pdf(legal_name, trade_name, number, entry, outgoing, requester):
    width, height = 100 * mm, 70 * mm
    margin = 4 * mm
    available = width - 2 * margin
    name = legal_name
    if trade_name and stringWidth(name, "Helvetica-Bold", 14) > available:
        name = trade_name
    order_label = number if number.upper().startswith("OS") else f"OS {number}"
    rows = [(name, 14, True), (order_label, 12, True),
            (f"NF de entrada: {entry}", 11, False)]
    if outgoing:
        rows.extend([("NF DE SAÍDA", 10, True), (outgoing, 24, True)])
    elif entry:
        rows.append(("Saída sem NF", 14, True))
    if requester:
        rows.append((f"Solicitante: {requester}", 11, False))

    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(width, height))
    canvas.setTitle(f"Etiqueta de entrega - {number}")
    scale = 1.0
    while True:
        blocks = []
        for value, size, bold in rows:
            style = ParagraphStyle("label", fontName="Helvetica-Bold" if bold else "Helvetica",
                                   fontSize=size * scale, leading=size * scale * 1.1)
            block = Paragraph(escape(value), style)
            blocks.append((block, block.wrap(available, height)[1]))
        gap = 3 * scale
        if sum(h + gap for _, h in blocks) <= height - 2 * margin:
            break
        scale *= 0.95
    y = height - margin
    for block, block_height in blocks:
        y -= block_height
        block.drawOn(canvas, margin, y)
        y -= gap
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()
