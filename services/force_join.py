"""Force Join যাচাই — শুধু Join Status দেখে, চ্যানেলে কিছু পোস্ট করে না।"""
import asyncio
import logging
import time
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from database import DB

logger = logging.getLogger(__name__)

# Membership ক্যাশ — একই ইউজারের প্রতিটি ট্যাপে Telegram-এ বারবার
# get_chat_member না ডেকে ৬০ সেকেন্ডের ফল মনে রাখি। বট স্লো লাগার মূল
# কারণ ছিল এটাই: প্রতিটি মেসেজ/ট্যাপে ২টি সিরিয়াল API কল, আর সমস্যা
# হলে ২ সেকেন্ডের রিট্রাই অপেক্ষা। ৬০ সেকেন্ড পর আবার নতুন করে যাচাই হবে।
_CACHE_TTL = 60
_member_cache: dict[int, tuple[float, list]] = {}


async def _check_one(bot: Bot, ch, user_id: int):
    """একটি চ্যানেলে ইউজারের স্ট্যাটাস দেখো।

    ফেরত: (channel_row, missing_bool, ok_bool) — ok=False মানে ক্ষণস্থায়ী
    ত্রুটিতে যাচাই হয়নি (গেট ছাড়াই এগোতে হবে, আর ক্যাশও করা যাবে না)।"""
    _id, chat_id, title, username, invite_link, _en = ch
    member = None
    failed = None
    for attempt in range(2):
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
            failed = None
            break
        except TelegramForbiddenError:
            # বট চ্যানেলের মেম্বার/অ্যাডমিনই নয় — রিট্রাই করে লাভ নেই, শুধু
            # প্রতিটি ট্যাপে ২ সেকেন্ড দেরি বাড়বে। গেট ছাড়াই এগোও; লগে
            # পরিষ্কার জানাও যাতে বটটিকে আবার অ্যাডমিন করা হয়।
            logger.warning(
                "force-join check %s: bot is not a member/admin of the channel — "
                "add the bot as admin, otherwise the gate cannot be enforced", chat_id)
            return ch, False, True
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
        return ch, True, True
    if failed is not None:
        # দুবারই ক্ষণস্থায়ী ত্রুটি — ইউজারকে ভুল করে গেট দেখিও না, গেট ছাড়াই এগোও
        logger.warning("force-join check %s failed twice, skipping gate: %s", chat_id, failed)
        return ch, False, False
    return ch, member.status in ("left", "kicked"), True


async def not_joined_channels(bot: Bot, user_id: int, fresh: bool = False) -> list:
    """যেসব চালু Force Join চ্যানেলে ইউজার জয়েন করেনি, সেগুলোর লিস্ট।

    fresh=True হলে ক্যাশ না দেখে Telegram-এ আবার যাচাই করে — /start আর
    Verify-এর মতো জায়গায় দরকার, কারণ ইউজার এইমাত্র জয়েন করে এসেছে
    হতে পারে (৬০ সেকেন্ডের পুরনো ক্যাশ তখন ভুল দেখাতো)।"""
    if await DB.get_setting("force_join", "1") != "1":
        return []
    now = time.monotonic()
    if not fresh:
        hit = _member_cache.get(user_id)
        if hit and hit[0] > now:
            return list(hit[1])
    channels = await DB.list_channels(only_enabled=True)
    if not channels:
        return []
    # দুটো চ্যানেলের যাচাই একসঙ্গে (আগে একটার পর একটা হতো — দ্বিগুণ দেরি)
    results = await asyncio.gather(
        *(_check_one(bot, ch, user_id) for ch in channels))
    missing = [ch for ch, is_missing, _ok in results if is_missing]
    # সব চ্যানেলের যাচাই সফল হলেই ক্যাশ করো — আংশিক ব্যর্থ হলে পরের বার আবার যাচাই
    if all(ok for _ch, _m, ok in results):
        _member_cache[user_id] = (now + _CACHE_TTL, missing)
    return missing
