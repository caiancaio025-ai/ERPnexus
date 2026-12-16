import asyncio
import json
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from cryptography.fernet import InvalidToken

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select

from app.auth.dependencies import require_module
from app.auth.router import current_user
from app.commercial import router as commercial
from app.commercial.models import CommercialQuote, CommercialCompanyProfile, IssuerMailProfile
from app.core.config import settings
from app.core.mail_signature import MailSignature, read_signature, save_signature
from app.core.quote_delivery_history import delivery_record, follow_up_due, mail_panel, save_record, status_at
from app.core.db import get_db
from app.core.issuer_mail_key import issuer_cipher
from app.core.quote_smtp import DEFAULT_BODY, FOLLOW_UP_BODY, compose, email_template, mailbox, message_body, transmit
from app.customers.models import CustomerContact
from app.laboratory import grouped_quote_router as grouped
from app.laboratory import router as lab
from app.laboratory.models import LaboratoryCustomer, LaboratoryGroupedQuote, LaboratoryQuote, LaboratoryWorkOrder

router = APIRouter()


@router.get("/mail-signatures/{code}")
async def my_signature(code: str, user=Depends(current_user)):
    signature = await asyncio.to_thread(read_signature, settings.storage_root, user.id, code)
    return {"signature": signature, "login_name": user.name}


@router.put("/mail-signatures/{code}")
async def update_my_signature(code: str, payload: MailSignature, db=Depends(get_db), user=Depends(current_user)):
    company = await db.scalar(select(CommercialCompanyProfile).where(CommercialCompanyProfile.company_code == code))
    if company is None:
        raise HTTPException(404, "Empresa não encontrada.")
    if payload.mode == "image" and not payload.image:
        raise HTTPException(422, "Escolha a imagem da assinatura.")
    if payload.mode == "default":
        payload = MailSignature()
    try:
        await asyncio.to_thread(save_signature, settings.storage_root, user.id, code, payload)
    except OSError as exc:
        raise HTTPException(503, "Falha ao salvar a assinatura. Verifique o armazenamento.") from exc
    return {"signature": payload, "login_name": user.name}


class SendQuote(BaseModel):
    recipients: list[str] = Field(min_length=1, max_length=100)
    retry_unknown: bool = False
    layout: Literal["artistic", "simple"] = "artistic"


class IssuerMailInput(BaseModel):
    use_google: bool
    sender: str = Field(default="", max_length=254)
    password: SecretStr | None = None
    body_template: str = Field(min_length=1, max_length=6000)
    follow_up_template: str | None = Field(default=None, min_length=1, max_length=6000)


def profile_output(profile):
    return {"sender": (profile.sender or "") if profile else "",
            "has_password": bool(profile and profile.encrypted_password),
            "use_google": bool(profile and profile.sender),
            "body_template": profile.body_template if profile else DEFAULT_BODY,
            "default_template": DEFAULT_BODY,
            "follow_up_template": email_template(profile, True),
            "default_follow_up_template": FOLLOW_UP_BODY}


CONFIG_ACCESS = [Depends(require_module("laboratorio"))]


@router.get("/commercial/settings/companies/{code}/quote-email", dependencies=[Depends(require_module("comercial"))])
@router.get("/laboratory/settings/companies/{code}/quote-email", dependencies=CONFIG_ACCESS)
async def read_profile(code: str, db=Depends(get_db), user=Depends(current_user)):
    lab._require_master_management(user)
    return profile_output(await db.get(IssuerMailProfile, code))


@router.put("/commercial/settings/companies/{code}/quote-email", dependencies=[Depends(require_module("comercial"))])
@router.put("/laboratory/settings/companies/{code}/quote-email", dependencies=CONFIG_ACCESS)
async def save_profile(code: str, payload: IssuerMailInput, db=Depends(get_db), user=Depends(current_user)):
    lab._require_master_management(user)
    company = await db.scalar(select(CommercialCompanyProfile).where(
        CommercialCompanyProfile.company_code == code).with_for_update())
    if company is None:
        raise HTTPException(404, "Empresa não encontrada.")
    profile = await db.get(IssuerMailProfile, code)
    if profile is None:
        profile = IssuerMailProfile(company_code=code)
        db.add(profile)
    template = payload.body_template.strip()
    if not template:
        raise HTTPException(422, "Preencha o texto do e-mail.")
    if payload.follow_up_template is not None:
        follow_up = payload.follow_up_template.strip()
        if not follow_up:
            raise HTTPException(422, "Preencha a mensagem de cobrança.")
        profile.follow_up_template = follow_up
    if payload.use_google:
        sender = mailbox(payload.sender)
        if not sender:
            raise HTTPException(422, "Confira o endereço da conta Google.")
        password = "".join(payload.password.get_secret_value().split()) if payload.password else ""
        if password:
            if len(password) != 16 or not password.isascii():
                raise HTTPException(422, "A senha de app do Google deve conter 16 caracteres.")
            try:
                profile.encrypted_password = issuer_cipher(settings.storage_root, create=True).encrypt(password.encode()).decode()
            except (ValueError, OSError) as exc:
                raise HTTPException(503, "Não foi possível proteger a senha no armazenamento da API.") from exc
        elif not profile.encrypted_password or profile.sender != sender:
            raise HTTPException(422, "Informe a senha de app da conta selecionada.")
        profile.sender = sender
    else:
        profile.sender = profile.encrypted_password = None
    profile.body_template = template
    await db.commit()
    return profile_output(profile)


def mail_settings(profile):
    if not profile or not profile.sender:
        return settings
    try:
        if not profile.encrypted_password:
            raise ValueError("Credencial ausente")
        password = issuer_cipher(settings.storage_root).decrypt(profile.encrypted_password.encode()).decode()
    except (OSError, ValueError, InvalidToken) as exc:
        raise HTTPException(503, "A credencial da empresa está indisponível. Confira a chave da instalação ou cadastre a senha novamente.") from exc
    return settings.model_copy(update={"smtp_from": profile.sender, "smtp_username": profile.sender,
        "smtp_password": password, "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_security": "starttls"})


async def contacts(db, customer_id):
    customer = await db.get(LaboratoryCustomer, customer_id) if customer_id else None
    if customer is None:
        return []
    result = {}
    def add(name, address):
        address = mailbox(address)
        if address:
            result.setdefault(address.casefold(), {"name": name, "email": address})
    add(customer.trade_name or customer.legal_name, customer.email)
    rows = await db.scalars(select(CustomerContact).where(
        CustomerContact.customer_id == customer_id, CustomerContact.is_active.is_(True)
    ).order_by(CustomerContact.receives_quotes.desc(), CustomerContact.name, CustomerContact.id))
    for row in rows:
        add(row.name, row.email)
    return list(result.values())


def register(prefix, module, model):
    access = Depends(require_module(module))

    async def context(db, quote_id, user, lock):
        if model is CommercialQuote:
            commercial._require_quote(user)
            quote = await commercial._quote_or_404(db, quote_id, for_update=lock)
            if quote.status not in {"issued", "approved"}:
                raise HTTPException(409, "Emita o orçamento antes de enviar.")
            return quote, quote.customer_id, f"{quote.quote_number} R{quote.revision:02d}", quote.company_code, []
        lab._require_quote_permission(user)
        if model is LaboratoryGroupedQuote:
            quote = await grouped._locked_quote(db, quote_id, write=lock)
            group = quote.group
            customer_id, number, company = group.customer_id, group.code, group.company_code
            orders = sorted(member.work_order_id for member in quote.work_orders)
        else:
            quote = await lab._quote_for_write_or_404(db, quote_id) if lock else await db.get(model, quote_id)
            if quote is None:
                raise HTTPException(404, "Orçamento não encontrado.")
            order = await lab._work_order_or_404(db, quote.work_order_id)
            if quote.issued_customer_id is None:
                frozen = await db.scalar(select(LaboratoryQuote.issued_pdf.is_not(None) | LaboratoryQuote.issued_simple_pdf.is_not(None)).where(LaboratoryQuote.id == quote_id))
                if frozen:
                    raise HTTPException(409, "Esta revisão foi emitida sem cliente vinculado. Vincule o cliente à OS e emita uma nova revisão.")
            customer_id = quote.issued_customer_id or order.customer_id
            if customer_id != order.customer_id:
                raise HTTPException(409, "O cliente da OS mudou após a emissão. Emita uma nova revisão.")
            issuer = json.loads(quote.company_snapshot) if quote.company_snapshot else {}
            number, company, orders = order.number, issuer.get("company_code") or order.company_code, [order.id]
        if quote.status != "emitted":
            raise HTTPException(409, "Emita o orçamento antes de enviar.")
        return quote, customer_id, f"{number} R{quote.revision:02d}", company, orders

    async def can_follow_up(db, quote, orders):
        if model is CommercialQuote:
            if quote.status != "issued":
                return False
            family = model.quote_number == quote.quote_number
        else:
            if orders and await db.scalar(select(LaboratoryWorkOrder.id).where(
                LaboratoryWorkOrder.id.in_(orders),
                (LaboratoryWorkOrder.is_cancelled | LaboratoryWorkOrder.is_inactive |
                 LaboratoryWorkOrder.status.in_(["approved", "rejected", "awaiting_parts", "awaiting_repair",
                     "in_repair", "in_testing", "completed", "awaiting_pickup", "delivered", "warranty",
                     "invoiced", "cancelled", "no_repair"]))).limit(1)):
                return False
            family = (model.group_id == quote.group_id if model is LaboratoryGroupedQuote
                      else model.work_order_id == quote.work_order_id)
        return not await db.scalar(select(model.id).where(family, model.revision > quote.revision,
            model.status != "draft").limit(1))

    @router.get(prefix + "/{quote_id}/email", dependencies=[access], name="quote_email_" + module + model.__name__)
    async def panel(quote_id: int, follow_up: bool = False, db=Depends(get_db), user=Depends(current_user)):
        quote, customer_id, number, company, orders = await context(db, quote_id, user, False)
        profile = await db.get(IssuerMailProfile, company)
        options = await contacts(db, customer_id)
        history = quote.email_history or {}
        deadlines = [due for contact in options if (due := follow_up_due(history.get(contact["email"].casefold(), {})))]
        available = bool(deadlines) and await can_follow_up(db, quote, orders)
        if follow_up and not available:
            raise HTTPException(409, "O acompanhamento está indisponível para esta revisão.")
        result = mail_panel(options, history, follow_up)
        result["follow_up_at"] = min(deadlines).isoformat() if available else None
        result["sender"] = profile.sender if profile and profile.sender else settings.smtp_from
        result["subject"] = f"Retorno sobre o orçamento nº {number}" if follow_up else f"Orçamento nº {number}"
        signature = await asyncio.to_thread(read_signature, settings.storage_root, user.id, company)
        result["body"] = message_body(number, "\n".join(signature.lines(user.name)), datetime.now(ZoneInfo(settings.smtp_timezone)).hour,
                                      email_template(profile, follow_up))
        return result

    @router.post(prefix + "/{quote_id}/email", dependencies=[access], name="send_email_" + module + model.__name__)
    async def send(quote_id: int, payload: SendQuote, follow_up: bool = False, db=Depends(get_db), user=Depends(current_user)):
        quote, customer_id, number, company, orders = await context(db, quote_id, user, True)
        options = await contacts(db, customer_id)
        allowed = {item["email"].casefold(): item["email"] for item in options}
        selected = list(dict.fromkeys(address.casefold() for address in payload.recipients))
        if any(address not in allowed for address in selected):
            raise HTTPException(422, "Selecione apenas endereços ativos do cadastro deste cliente.")
        now = datetime.now(UTC)
        history = dict(quote.email_history or {})
        if follow_up and not await can_follow_up(db, quote, orders):
            raise HTTPException(409, "O acompanhamento está indisponível para esta revisão.")
        recipients = []
        for address in selected:
            original = history.get(address, {})
            if follow_up:
                due = follow_up_due(original)
                if due is None or now < due:
                    raise HTTPException(409, "Aguarde três dias após o envio confirmado para este destinatário.")
            state = status_at(delivery_record(original, follow_up), now)
            if state == "pending" or (state == "unknown" and not payload.retry_unknown):
                raise HTTPException(409, "Já existe uma tentativa em andamento ou sem confirmação. Atualize os destinatários.")
            if state != "accepted":
                recipients.append(allowed[address])
        if not recipients:
            return mail_panel(options, history, follow_up)

        if payload.layout == "simple" and model is not LaboratoryQuote:
            raise HTTPException(422, "O modelo simplificado é específico do orçamento individual da OS.")
        if model is LaboratoryGroupedQuote:
            pdf = await grouped._stored_pdf(db, quote)
        elif model is CommercialQuote:
            pdf = (await commercial.quote_pdf(quote_id, user, db)).body
            if not await db.scalar(select(CommercialQuote.issued_pdf.is_not(None)).where(CommercialQuote.id == quote_id)):
                quote.issued_pdf = pdf
        else:
            pdf = (await lab.quote_pdf_endpoint(quote_id, True, user, db, layout=payload.layout)).body
            if payload.layout == "simple":
                quote.issued_simple_pdf = pdf
            else:
                quote.issued_pdf = pdf
            quote.issued_customer_id = customer_id
        try:
            profile = await db.get(IssuerMailProfile, company)
            transport = mail_settings(profile)
            signature = await asyncio.to_thread(read_signature, settings.storage_root, user.id, company)
            msg = compose(transport, user, number, company, recipients, pdf,
                          email_template(profile, follow_up), signature=signature)
            if follow_up:
                msg.replace_header("Subject", f"Retorno sobre o orçamento nº {number}")
        except (ValueError, KeyError, OSError) as exc:
            raise HTTPException(503, "Confira as configurações de SMTP, remetente, fuso horário e logo na API.") from exc

        attempt = str(uuid4())
        for addr in recipients:
            save_record(history, addr.casefold(), {"status": "pending", "time": now.isoformat(),
                        "sender": user.name, "attempt": attempt,
                        **({"layout": payload.layout} if model is LaboratoryQuote else {})}, follow_up)
        quote.email_history = history
        await db.commit()

        results = await asyncio.to_thread(transmit, transport, msg, recipients)
        # Registra a resposta mesmo se o cliente/cadastro mudar durante o SMTP.
        if model is LaboratoryGroupedQuote:
            await grouped._locked_quote(db, quote_id, write=True)
        affected_orders = [await lab._work_order_or_404(db, key, for_update=True) for key in orders]
        quote = await db.scalar(select(model).where(model.id == quote_id)
                                .with_for_update(of=model).execution_options(populate_existing=True))
        history = dict(quote.email_history or {})
        when = datetime.now(UTC)
        accepted = False
        for addr, result in results.items():
            key = addr.casefold()
            record = delivery_record(history[key], follow_up)
            if record.get("attempt") == attempt:
                save_record(history, key, {**record, "status": result, "time": when.isoformat(),
                            "notice": getattr(results, "notice", "") if result != "accepted" else ""}, follow_up)
                accepted |= result == "accepted"
        quote.email_history = history
        if accepted and not follow_up:
            quote.emailed_at = when
            for order in affected_orders:
                if order.status != "awaiting_approval":
                    continue
                lab.replace_flags(order, {"quote_ready", "quote_sent"}, user.id)
                order.version += 1
        await db.commit()
        return mail_panel(options, history, follow_up)


register("/laboratory/quotes", "laboratorio", LaboratoryQuote)
register("/laboratory/grouped-quotes", "laboratorio", LaboratoryGroupedQuote)
register("/commercial/quotes", "comercial", CommercialQuote)
