"""Smoke test — Telegram নেটওয়ার্ক ছাড়াই Dispatcher + সব Router লোড হয় কি না যাচাই।

চালানো: ./venv/bin/python tests/test_smoke.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["BOT_TOKEN"] = "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"

from aiogram import Bot, Dispatcher  # noqa: E402
from aiogram.fsm.storage.memory import MemoryStorage  # noqa: E402
from handlers import user as user_handlers  # noqa: E402
from handlers import upload as upload_handlers  # noqa: E402
from admin import panel as admin_panel  # noqa: E402
from admin import collections as admin_collections  # noqa: E402


async def main():
    bot = Bot(token=os.environ["BOT_TOKEN"])
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(upload_handlers.router)
    dp.include_router(admin_collections.router)
    dp.include_router(admin_panel.router)
    dp.include_router(user_handlers.router)

    # প্রতিটি রাউটারে হ্যান্ডলার আছে কি না
    counts = {
        "user": len(user_handlers.router.message.handlers) + len(user_handlers.router.callback_query.handlers),
        "upload": len(upload_handlers.router.message.handlers) + len(upload_handlers.router.callback_query.handlers),
        "admin_panel": len(admin_panel.router.message.handlers) + len(admin_panel.router.callback_query.handlers),
        "collections": len(admin_collections.router.message.handlers) + len(admin_collections.router.callback_query.handlers),
    }
    print("handler counts:", counts)
    assert all(v > 0 for v in counts.values()), "কোনো রাউটার খালি!"
    assert counts["admin_panel"] >= 10, "Admin Panel-এর হ্যান্ডলার কম!"
    await bot.session.close()
    print("✅ Smoke test পাস — সব Router লোড হয়েছে, Dispatcher তৈরি হয়েছে")


if __name__ == "__main__":
    asyncio.run(main())
