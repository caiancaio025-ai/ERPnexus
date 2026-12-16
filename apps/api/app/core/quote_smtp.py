"""Mensagem e transporte dos orçamentos, sem dependência do banco."""
from base64 import b64decode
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


DEFAULT_BODY = """Prezado, {saudacao}.

Espero que esteja bem.

Segue em anexo o orçamento nº {orcamento}.

O documento segue para sua análise e conferência.

Caso haja alguma necessidade adicional, ajuste ou esclarecimento, fico à disposição para auxiliá-lo.

Atenciosamente.

{assinatura}"""


FOLLOW_UP_BODY = """Prezado(a), {saudacao}.

Teve a oportunidade de avaliar o orçamento nº {orcamento}?

Para organizarmos a programação do serviço, poderia nos confirmar se podemos prosseguir conforme a proposta? Se a análise ainda estiver em andamento, agradeço se puder nos indicar uma previsão de retorno.

Caso precise de algum ajuste ou esclarecimento para decidir, fico à disposição.

Atenciosamente,

{assinatura}"""


def email_template(profile, follow_up):
    if follow_up:
        return (profile.follow_up_template if profile else None) or FOLLOW_UP_BODY
    return profile.body_template if profile else DEFAULT_BODY


def message_body(number, signature, hour, template=DEFAULT_BODY):
    greeting = "bom dia" if 5 <= hour < 12 else "boa tarde" if 12 <= hour < 18 else "boa noite"
    body = template.replace("{saudacao}", greeting).replace("{orcamento}", number)
    if "{assinatura}" not in body:
        body += "\n\n{assinatura}"
    return body.replace("{assinatura}", signature)


def compose(settings, user, number, company_code, recipients, attachment, template=DEFAULT_BODY, *, signature=None):
    sender = mailbox(settings.smtp_from)
    if not settings.smtp_host or not sender or settings.smtp_security not in {"starttls", "ssl"}:
        raise ValueError("Configure o servidor SMTP, o remetente e a segurança TLS na API.")
    if not 1 <= settings.smtp_port <= 65535 or bool(settings.smtp_username) != bool(settings.smtp_password):
        raise ValueError("Confira a porta e as credenciais SMTP da API.")
    now = datetime.now(ZoneInfo(settings.smtp_timezone))
    lines = signature.lines(user.name) if signature else [user.name]
    body = message_body(number, "\n".join(lines), now.hour, template)
    assets = Path(__file__).resolve().parents[1] / "laboratory/assets"
    logo = assets / ("universo_entrega.png" if company_code == "universo_eletronica" else "gear_logo.png")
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
    marker = make_msgid()
    content = message_body(number, marker, now.hour, template)
    html = "<br>".join(escape(line) for line in content.splitlines())
    mode = signature.mode if signature else "default"
    image = None
    subtype = "png"
    if mode == "default":
        image = logo.read_bytes()
    elif signature.image:
        prefix, data = signature.image.split(",", 1)
        image = b64decode(data, validate=True)
        subtype = "jpeg" if "jpeg" in prefix else "png"
    parts = []
    if mode != "image":
        parts.append(f"<strong>{escape(lines[0])}</strong>")
        parts.extend(escape(line) for line in lines[1:])
    if image:
        width = {"default": 92, "image": 420, "text": 132}[mode]
        alt = escape(user.name) if mode == "image" else "Logo da empresa"
        parts.append(f'<img src="cid:{cid[1:-1]}" width="{width}" alt="{alt}" '
                     'style="max-width:100%;height:auto;margin-top:6px">')
    block = '<span style="font:15px/1.5 Arial,sans-serif">' + "<br>".join(parts) + "</span>"
    msg.add_alternative("<div>" + html.replace(escape(marker), block) + "</div>", subtype="html")
    if image:
        msg.get_payload()[1].add_related(image, maintype="image", subtype=subtype, cid=cid, disposition="inline")
    msg.add_attachment(attachment, maintype="application", subtype="pdf", filename=f"Orçamento {number}.pdf")
    return msg


class DeliveryResults(dict):
    def __init__(self, recipients, status, notice):
        super().__init__(dict.fromkeys(recipients, status))
        self.notice = notice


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
        results = DeliveryResults(recipients, "accepted", "")
        if refused:
            results.update(dict.fromkeys(refused, "refused"))
            results.notice = "O servidor SMTP recusou este destinatário. Confira o endereço no cadastro do cliente."
        return results
    except smtplib.SMTPAuthenticationError:
        return DeliveryResults(recipients, "refused", "Autenticação recusada. Confira o remetente e a senha de app da empresa.")
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPResponseException):
        return DeliveryResults(recipients, "refused", "O servidor SMTP recusou o envio. Confira o remetente e os destinatários.")
    except (OSError, smtplib.SMTPException):
        if submitting:
            return DeliveryResults(recipients, "unknown", "A conexão caiu durante o envio. Confira o provedor antes de repetir.")
        return DeliveryResults(recipients, "refused", "Falha na conexão SMTP. Confira a rede e a configuração do servidor.")
    finally:
        if client is not None:
            try:
                client.quit()
            except (OSError, smtplib.SMTPException):
                client.close()
