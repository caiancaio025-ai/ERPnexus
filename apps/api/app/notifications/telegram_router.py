"""Administração dos destinos de notificações compartilhadas da equipe."""
import asyncio
import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.router import current_user
from app.core.config import settings
from app.core.db import get_db
from app.notifications.models import TelegramConfig, TelegramDelivery
from app.notifications.service import MODULES
from app.notifications.telegram_credentials import read_token, encrypt_token
from app.notifications.telegram_bot import TelegramFailure, call_bot, topic_address

router = APIRouter(prefix="/notifications/telegram")
Db = Annotated[AsyncSession, Depends(get_db)]


def manager(user: Annotated[User, Depends(current_user)]):
    if user.role not in {"super_admin", "gestao"}:
        raise HTTPException(403, "Somente Gestão pode configurar o grupo da equipe.")


class Routes(BaseModel):
    routes: dict[str, str] = Field(max_length=8)
    token: SecretStr | None = None


async def config_row(db, lock=False):
    query = select(TelegramConfig).where(TelegramConfig.id == 1)
    return (await db.scalars(query.with_for_update() if lock else query)).one()


async def summary(db, config):
    return {"routes": config.routes, "bot_ready": bool(config.encrypted_token or settings.telegram_bot_token),
            "pending": await db.scalar(select(func.count(TelegramDelivery.id))),
            "last_sent": config.last_sent, "last_error": config.last_error}


@router.get("", dependencies=[Depends(manager)])
async def read_config(db: Db):
    return await summary(db, await config_row(db))


@router.put("", dependencies=[Depends(manager)])
async def save_config(payload: Routes, db: Db):
    routes = {}
    chats = set()
    try:
        for module, link in payload.routes.items():
            if module not in MODULES:
                raise ValueError("Setor desconhecido.")
            chat, topic = topic_address(link)
            chats.add(chat)
            routes[module] = f"https://t.me/c/{str(chat)[4:]}/{topic}"
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if len(chats) > 1:
        raise HTTPException(422, "Use tópicos do mesmo grupo.")
    config = await config_row(db, lock=True)
    token = payload.token.get_secret_value().strip() if payload.token else ""
    if token:
        if not re.fullmatch(r"[0-9]{1,20}:[A-Za-z0-9_-]{20,150}", token):
            raise HTTPException(422, "Confira o token fornecido pelo BotFather.")
        try:
            bot = await asyncio.to_thread(call_bot, token, "getMe", {})
        except TelegramFailure as exc:
            raise HTTPException(422, "Não foi possível validar o token com o Telegram.") from exc
        if not bot.get("is_bot"):
            raise HTTPException(422, "O Telegram não reconheceu o bot.")
    if routes:
        try:
            active_token = token or read_token(config, settings)
        except ValueError as exc:
            raise HTTPException(503, str(exc)) from None
        if not active_token:
            raise HTTPException(409, "Informe o token do bot nesta tela.")
        try:
            chat_info = await asyncio.to_thread(call_bot, active_token,
                                                "getChat", {"chat_id": next(iter(chats))})
        except TelegramFailure as exc:
            raise HTTPException(422, "Não foi possível conferir o grupo. Verifique o token, o link e se o bot está no grupo.") from exc
        if chat_info.get("type") != "supergroup" or not chat_info.get("is_forum"):
            raise HTTPException(422, "Ative Tópicos no grupo do Telegram.")
    if token:
        try:
            config.encrypted_token = encrypt_token(token, settings.storage_root)
        except (ValueError, OSError):
            raise HTTPException(503, "Não foi possível proteger o token no armazenamento da API.") from None
        config.resume_at = None
    changed = [key for key, value in config.routes.items() if routes.get(key) != value]
    if changed:
        await db.execute(delete(TelegramDelivery).where(TelegramDelivery.module.in_(changed)))
    config.routes = routes
    config.last_error = None
    await db.commit()
    return await summary(db, config)


@router.post("/test/{module}", dependencies=[Depends(manager)])
async def test_topic(module: str, db: Db):
    config = await config_row(db, lock=True)
    route = config.routes.get(module)
    if not (config.encrypted_token or settings.telegram_bot_token) or not route:
        raise HTTPException(409, "Configure o bot e salve o tópico antes de testar.")
    db.add(TelegramDelivery(module=module, route=route, message="Teste de notificação do Sêntico ERP."))
    await db.commit()
    return await summary(db, config)
