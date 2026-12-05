"""Force Join যাচাই — শুধু Join Status দেখে, চ্যানেলে কিছু পোস্ট করে না।"""
import asyncio
import logging
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from database import DB

logger = logging.getLogger(__name__)


async def not_joined_channels(bot: Bot, user_id: int) -> list:
    """যেসব চালু Force Join চ্যানেলে ইউজার জয়েন করেনি, সেগুলোর লিস্ট।"""
    if await DB.get_setting("force_join", "1") != "1":
        return []
    channels = await DB.list_channels(only_enabled=True)
    missing = []
    for ch in channels:
        _id, chat_id, title, username, invite_link, _en = ch
        member = None
        failed = None
        for attempt in range(2):
            try:
                member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
                failed = None
                break
            except TelegramBadRequest as e:
                # নিশ্চিত API ত্রুটি (ভুল ID / বট অ্যাডমিন নয়) — রিট্রাই নয়, Join বাটন দেখাও
                logger.warning("force-join check %s: %s", chat_id, e)
                failed = "bad_request"
                break
            except Exception as e:
                # ক্ষণস্থায়ী ত্রুটি (যেমন proxy timeout) — একবার রিট্রাই করো
                failed = e
                if attempt == 0:
                    await asyncio.sleep(2)
        if failed == "bad_request":
            missing.append(ch)
        elif failed is not None:
            # দুবারই ক্ষণস্থায়ী ত্রুটি — ইউজারকে ভুল করে গেট দেখিও না, গেট ছাড়াই এগোও
            logger.warning("force-join check %s failed twice, skipping gate: %s", chat_id, failed)
            continue
        elif member.status in ("left", "kicked"):
            missing.append(ch)
    return missing
