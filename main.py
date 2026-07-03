from __future__ import annotations

import asyncio
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Update
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from bot import runtime
from bot.config import load_config
from bot.db import Database
from bot.handlers.activation import router as activation_router
from bot.handlers.admin_panel import router as admin_panel_router
from bot.handlers.common import router as common_router
from bot.handlers.moderation import router as moderation_router
from bot.handlers.system_messages import router as system_messages_router
from bot.handlers.triggers import router as triggers_router
from bot.handlers.welcome import router as welcome_router


async def on_startup(bot: Bot) -> None:
    assert runtime.config is not None
    await bot.set_webhook(
        url=runtime.config.webhook_url,
        secret_token=runtime.config.webhook_secret,
        drop_pending_updates=False,
    )
    logging.info("Webhook set to %s", runtime.config.webhook_url)


async def on_shutdown(bot: Bot) -> None:
    await bot.delete_webhook(drop_pending_updates=False)
    await bot.session.close()


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(activation_router)
    dp.include_router(admin_panel_router)
    dp.include_router(triggers_router)
    dp.include_router(welcome_router)
    dp.include_router(moderation_router)
    dp.include_router(system_messages_router)
    dp.include_router(common_router)
    return dp


def create_app() -> web.Application:
    config = load_config()
    db = Database(config.db_path)
    db.initialize()

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = create_dispatcher()

    runtime.config = config
    runtime.db = db
    runtime.bot = bot

    app = web.Application()
    app["bot"] = bot
    app["dp"] = dp

    app.router.add_get("/healthz", lambda request: web.json_response({"ok": True}))
    webhook_handler = SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=config.webhook_secret)
    webhook_handler.register(app, path=config.webhook_path)

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    setup_application(app, dp, bot=bot)
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    app = create_app()
    port = runtime.config.port if runtime.config else 10000
    web.run_app(app, host="0.0.0.0", port=port)
