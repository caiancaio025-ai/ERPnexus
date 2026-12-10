import asyncio
import json
from datetime import UTC, datetime, timedelta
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
from app.core.db import get_db
from app.core.issuer_mail_key import issuer_cipher
from app.core.quote_smtp import DEFAULT_BODY, compose, mailbox, message_body, transmit
from app.customers.models import CustomerContact
from app.laboratory import grouped_quote_router as grouped
from app.laboratory import router as lab
from app.laboratory.models import LaboratoryCustomer, LaboratoryGroupedQuote, LaboratoryQuote

router = APIRouter()
PENDING_LIMIT = timedelta(minutes=10)


class SendQuote(BaseModel):
    recipients: list[str] = Field(min_length=1, max_length=100)
    retry_unknown: bool = False


class IssuerMailInput(BaseModel):
    use_google: bool
    sender: str = Field(default="", max_length=254)
    password: SecretStr | None = None
    body_template: str = Field(min_length=1, max_length=6000)


def profile_output(profile):
    return {"sender": (profile.sender or "") if profile else "",
            "has_password": bool(profile and profile.encrypted_password),
            "use_google": bool(profile and profile.sender),
            "body_template": profile.body_template if profile else DEFAULT_BODY,
            "default_template": DEFAULT_BODY}


CONFIG_ACCESS = [Depends(require_module("laboratorio"))]


@router.get("/laboratory/settings/companies/{code}/quote-email", dependencies=CONFIG_ACCESS)
async def read_profile(code: str, db=Depends(get_db), user=Depends(current_user)):
    lab._require_master_management(user)
    return profile_output(await db.get(IssuerMailProfile, code))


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


def status_at(record, now):
    status = record.get("status")
    if status == "pending" and now - datetime.fromisoformat(record["time"]) > PENDING_LIMIT:
        return "unknown"
    return status


def mail_panel(options, history):
    now = datetime.now(UTC)
    return {"contacts": options, "history": [
        {**record, "email": address, "status": status_at(record, now)}
        for address, record in (history or {}).items()
    ]}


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
                frozen = await db.scalar(select(LaboratoryQuote.issued_pdf.is_not(None)).where(LaboratoryQuote.id == quote_id))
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

    @router.get(prefix + "/{quote_id}/email", dependencies=[access], name="quote_email_" + module + model.__name__)
    async def panel(quote_id: int, db=Depends(get_db), user=Depends(current_user)):
        quote, customer_id, number, company, _ = await context(db, quote_id, user, False)
        profile = await db.get(IssuerMailProfile, company)
        result = mail_panel(await contacts(db, customer_id), quote.email_history)
        result["sender"] = profile.sender if profile and profile.sender else settings.smtp_from
        result["subject"] = f"Orçamento nº {number}"
        result["body"] = message_body(number, user.name, datetime.now(ZoneInfo(settings.smtp_timezone)).hour,
                                      profile.body_template if profile else DEFAULT_BODY)
        return result

    @router.post(prefix + "/{quote_id}/email", dependencies=[access], name="send_email_" + module + model.__name__)
    async def send(quote_id: int, payload: SendQuote, db=Depends(get_db), user=Depends(current_user)):
        quote, customer_id, number, company, orders = await context(db, quote_id, user, True)
        options = await contacts(db, customer_id)
        allowed = {item["email"].casefold(): item["email"] for item in options}
        selected = list(dict.fromkeys(address.casefold() for address in payload.recipients))
        if any(address not in allowed for address in selected):
            raise HTTPException(422, "Selecione apenas endereços ativos do cadastro deste cliente.")
        now = datetime.now(UTC)
        history = dict(quote.email_history or {})
        recipients = []
        for address in selected:
            state = status_at(history.get(address, {}), now)
            if state == "pending" or (state == "unknown" and not payload.retry_unknown):
                raise HTTPException(409, "Já existe uma tentativa em andamento ou sem confirmação. Atualize os destinatários.")
            if state != "accepted":
                recipients.append(allowed[address])
        if not recipients:
            return mail_panel(options, history)

        if model is LaboratoryGroupedQuote:
            pdf = await grouped._stored_pdf(db, quote)
        elif model is CommercialQuote:
            pdf = (await commercial.quote_pdf(quote_id, user, db)).body
            quote.issued_pdf = pdf
        else:
            pdf = (await lab.quote_pdf_endpoint(quote_id, True, user, db)).body
            quote.issued_pdf, quote.issued_customer_id = pdf, customer_id
        try:
            profile = await db.get(IssuerMailProfile, company)
            transport = mail_settings(profile)
            msg = compose(transport, user, number, company, recipients, pdf,
                          profile.body_template if profile else DEFAULT_BODY)
        except (ValueError, KeyError, OSError) as exc:
            raise HTTPException(503, "Confira as configurações de SMTP, remetente, fuso horário e logo na API.") from exc

        attempt = str(uuid4())
        for addr in recipients:
            history[addr.casefold()] = {"status": "pending", "time": now.isoformat(),
                                        "sender": user.name, "attempt": attempt}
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
            if history[key]["attempt"] == attempt:
                history[key] = {**history[key], "status": result, "time": when.isoformat(),
                                "notice": getattr(results, "notice", "") if result != "accepted" else ""}
                accepted |= result == "accepted"
        quote.email_history = history
        if accepted:
            quote.emailed_at = when
            for order in affected_orders:
                await lab._set_work_order_substatus(db, work_order=order, code="quote_sent", active=True, user_id=user.id)
                order.version += 1
        await db.commit()
        return mail_panel(options, history)


register("/laboratory/quotes", "laboratorio", LaboratoryQuote)
register("/laboratory/grouped-quotes", "laboratorio", LaboratoryGroupedQuote)
register("/commercial/quotes", "comercial", CommercialQuote)
