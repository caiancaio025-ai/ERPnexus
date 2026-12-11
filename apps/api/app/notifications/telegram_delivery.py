"""Entrega da fila após o commit do evento. Um envio por vez, inclusive com vários workers."""
import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text

from app.core.config import settings
from app.core.db import session_factory
from app.notifications.models import TelegramConfig, TelegramDelivery
from app.notifications.telegram_credentials import read_token
from app.notifications.telegram_bot import TelegramFailure, call_bot, group_message, topic_address

log = logging.getLogger(__name__)


async def enqueue(db, module, action, title, order_number=None, entity_id=None):
    if not module:
        return
    config = await db.get(TelegramConfig, 1)
    if config and (link := config.routes.get(module)) and (config.encrypted_token or settings.telegram_bot_token):
        message = group_message(module, action, title, order_number)
        if not order_number and entity_id is not None:
            message += f" · Registro #{entity_id}"
        db.add(TelegramDelivery(module=module, route=link, message=message))


async def deliver_one():
    now = datetime.now(UTC)
    async with session_factory.begin() as db:
        if not await db.scalar(text("SELECT pg_try_advisory_xact_lock(717625940)")):
            return 3
        config = await db.scalar(select(TelegramConfig).where(TelegramConfig.id == 1).with_for_update())
        item = await db.scalar(select(TelegramDelivery).where(TelegramDelivery.next_try <= now)
                               .order_by(TelegramDelivery.id).limit(1).with_for_update())
        if item is None:
            return 5
        if not config or config.routes.get(item.module) != item.route:
            await db.delete(item)
            return 0
        if config.resume_at and config.resume_at > now:
            return min(30, (config.resume_at - now).total_seconds())
        try:
            token = read_token(config, settings)
        except ValueError as exc:
            config.last_error = str(exc)
            return 30
        if not token:
            config.last_error = "Cadastre o token em Notificações → Telegram."
            return 30
        chat, topic = topic_address(item.route)
        try:
            await asyncio.to_thread(call_bot, token, "sendMessage",
                                    {"chat_id": chat, "message_thread_id": topic, "text": item.message})
        except TelegramFailure as exc:
            item.attempts += 1
            delay = max(exc.delay, min(3600, 5 * 2**min(item.attempts, 10)))
            item.next_try = datetime.now(UTC) + timedelta(seconds=delay)
            config.last_error = f"Falha no setor {item.module} (HTTP {exc.status}). Confira o bot e o tópico."
            if exc.status in (401, 403, 429):
                config.resume_at = item.next_try
            return 3
        await db.delete(item)
        config.last_sent = datetime.now(UTC)
        config.resume_at = config.last_sent + timedelta(seconds=3.2)
        return 3.2


async def delivery_loop(stop):
    while not stop.is_set():
        try:
            delay = await deliver_one()
        except Exception:
            log.warning("Fila do Telegram indisponível. Nova tentativa em 30 segundos.")
            delay = 30
        try:
            await asyncio.wait_for(stop.wait(), timeout=delay)
        except TimeoutError:
            pass
