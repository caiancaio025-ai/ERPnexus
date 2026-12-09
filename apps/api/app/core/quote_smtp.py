"""Mensagem e transporte dos orçamentos, sem dependência do banco."""
import smtplib
import ssl
from datetime import datetime
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo


def mailbox(value):
    value = (value or "").strip()
    if not value or not value.isascii() or any(ord(c) < 33 for c in value):
        return None
    try:
        address = Address(addr_spec=value)
        if not address.username or "." not in address.domain or address.addr_spec != value:
            return None
        return value
    except (ValueError, HeaderParseError):
        return None


def message_body(number, signature, hour):
    greeting = "bom dia" if 5 <= hour < 12 else "boa tarde" if 12 <= hour < 18 else "boa noite"
    return "\n\n".join([
        f"Prezado, {greeting}.", "Espero que esteja bem.",
        f"Segue em anexo o orçamento nº {number}.",
        "O documento segue para sua análise e conferência.",
        "Caso haja alguma necessidade adicional, ajuste ou esclarecimento, fico à disposição para auxiliá-lo.",
        "Atenciosamente.", signature,
    ])


def compose(settings, user, number, company_code, recipients, attachment):
    sender = mailbox(settings.smtp_from)
    if not settings.smtp_host or not sender or settings.smtp_security not in {"starttls", "ssl"}:
        raise ValueError("Configure o servidor SMTP, o remetente e a segurança TLS na API.")
    if not 1 <= settings.smtp_port <= 65535 or bool(settings.smtp_username) != bool(settings.smtp_password):
        raise ValueError("Confira a porta e as credenciais SMTP da API.")
    now = datetime.now(ZoneInfo(settings.smtp_timezone))
    body = message_body(number, user.name, now.hour)
    logo = Path(__file__).resolve().parents[1] / "laboratory/assets/gear_logo.png"
    if settings.smtp_logo_directory and Path(company_code).name == company_code:
        custom = Path(settings.smtp_logo_directory) / f"{company_code}.png"
        if custom.is_file():
            logo = custom
    cid = make_msgid()
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    if mailbox(user.email):
        msg["Reply-To"] = user.email
    msg["Subject"] = f"Orçamento nº {number}"
    msg["Date"] = format_datetime(now)
    msg["Message-ID"] = make_msgid()
    msg.set_content(body)
    html = "".join(f"<p>{escape(p)}</p>" for p in body.split("\n\n"))
    msg.add_alternative(html + f'<img src="cid:{cid[1:-1]}" width="92" alt="Logo da empresa">', subtype="html")
    msg.get_payload()[1].add_related(logo.read_bytes(), maintype="image", subtype="png", cid=cid, disposition="inline")
    msg.add_attachment(attachment, maintype="application", subtype="pdf", filename=f"Orçamento {number}.pdf")
    return msg


def transmit(settings, msg, recipients):
    """Somente a resposta final a DATA confirma aceitação. QUIT não muda o resultado."""
    client = None
    submitting = False
    try:
        context = ssl.create_default_context()
        if settings.smtp_security == "ssl":
            client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=context)
        else:
            client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
            client.starttls(context=context)
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        submitting = True
        refused = client.send_message(msg, from_addr=settings.smtp_from, to_addrs=recipients)
        return {addr: "refused" if addr in refused else "accepted" for addr in recipients}
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPResponseException):
        return dict.fromkeys(recipients, "refused")
    except (OSError, smtplib.SMTPException):
        return dict.fromkeys(recipients, "unknown" if submitting else "refused")
    finally:
        if client is not None:
            try:
                client.quit()
            except (OSError, smtplib.SMTPException):
                client.close()
