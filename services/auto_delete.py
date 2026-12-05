"""Persistent Auto Delete Scheduler.

DB-ভিত্তিক: বট Restart হলেও scheduled_deletions টেবিল থেকে
বাকি কাজগুলো আবার তুলে নেওয়া হয়। শুধু ইউজারের কাছে পাঠানো
মেসেজ ডিলিট হয় — সংরক্ষিত মূল ফাইল ডিলিট হয় না।
"""
import asyncio
import logging
import time
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from database import DB

logger = logging.getLogger(__name__)


async def auto_delete_loop(bot: Bot):
    while True:
        try:
            now = int(time.time())
            for del_id, chat_id, message_id in await DB.due_deletions(now):
                try:
                    await bot.delete_message(chat_id, message_id)
                except TelegramBadRequest:
                    pass  # মেসেজ আগেই ডিলিট / পাওয়া যায়নি — সমস্যা নেই
                except Exception as e:
                    logger.warning("auto-delete %s/%s: %s", chat_id, message_id, e)
                finally:
                    await DB.remove_deletion(del_id)
        except Exception as e:
            logger.exception("auto_delete_loop: %s", e)
            await DB.log_error("auto_delete_loop", str(e))
        await asyncio.sleep(30)
