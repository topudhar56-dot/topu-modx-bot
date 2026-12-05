"""Entry point — Aiogram 3.x + SQLite + Persistent Auto Delete Scheduler.

চালানো:
    cp .env.example .env   # BOT_TOKEN বসান
    ./venv/bin/python main.py

চ্যানেলে কোনো মেসেজ পাঠানো হয় না — সব ফাইল ব্যবহারকারীর Private Chat-এ যায়।
"""
import asyncio
import logging
import os
import re
import ssl
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent
from aiogram.utils.token import TokenValidationError

from config import CONFIG
from database import DB
from services.auto_delete import auto_delete_loop
from handlers import user as user_handlers
from handlers import upload as upload_handlers
from admin import panel as admin_panel
from admin import collections as admin_collections

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout),
              logging.FileHandler("bot.log", encoding="utf-8")],
)
logger = logging.getLogger(__name__)


async def on_error(event: ErrorEvent):
    logger.exception("update error: %s", event.exception)
    try:
        await DB.log_error("dispatcher", str(event.exception))
    except Exception:
        pass


TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]{30,}$")


async def main():
    if not CONFIG.bot_token or not TOKEN_RE.match(CONFIG.bot_token):
        logger.error("BOT_TOKEN সঠিক নয়! .env ফাইলে BotFather থেকে নতুন টোকেন বসান।")
        raise SystemExit(1)
    await DB.init()
    try:
        # এই VM-এ বাইরের নেট সরাসরি যায় না — egress proxy লাগে, আর proxy-র
        # TLS সার্টিফিকেটের জন্য SSL_CERT_FILE-এর CA bundle লাগে।
        # Aiogram নিজে proxy/CA ধরে না, তাই session এখানে বানানো হলো।
        # অন্য সার্ভারে proxy env না থাকলে session সাধারণভাবে কাজ করবে।
        proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")
        session = AiohttpSession(proxy=proxy) if proxy else AiohttpSession()
        ca_file = os.getenv("SSL_CERT_FILE", "")
        if ca_file and os.path.exists(ca_file):
            session._connector_init["ssl"] = ssl.create_default_context(cafile=ca_file)
        bot = Bot(token=CONFIG.bot_token, session=session,
                  default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError:
        logger.error("BOT_TOKEN সঠিক নয়! .env ফাইলে BotFather থেকে নতুন টোকেন বসান।")
        raise SystemExit(1)
    dp = Dispatcher(storage=MemoryStorage())
    # ক্রম জরুরি: নির্দিষ্ট হ্যান্ডলার (upload/collection) আগে,
    # সাধারণ admin_callbacks ও menu_handler পরে — নাহলে সাধারণটা আপডেট খেয়ে ফেলবে।
    dp.include_router(upload_handlers.router)
    dp.include_router(admin_collections.router)
    dp.include_router(admin_panel.router)
    dp.include_router(user_handlers.router)
    dp.errors.register(on_error)
    # Persistent Auto Delete: DB-তে থাকা বাকি শিডিউলগুলো Restart-এর পরও চলবে
    asyncio.create_task(auto_delete_loop(bot))
    me = await bot.me()
    logger.info("Bot started: @%s (id=%s)", me.username, me.id)
    await dp.start_polling(bot, allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")
