"""ফাইল পাঠানো + Auto Delete-এর জন্য DB-তে শিডিউল করা।

নিয়ম: ফাইল শুধু ব্যবহারকারীর Private Chat-এ যায়।
চ্যানেলে কোনো ফাইল/মেসেজ/নোটিফিকেশন পাঠানো হয় না।
"""
import time
from aiogram import Bot
from aiogram.types import InputMediaPhoto, InputMediaVideo, InputMediaDocument, InputMediaAudio
from database import DB

SENDERS = {
    "photo": lambda bot, chat, fid, cap: bot.send_photo(chat, fid, caption=cap or None),
    "video": lambda bot, chat, fid, cap: bot.send_video(chat, fid, caption=cap or None),
    "audio": lambda bot, chat, fid, cap: bot.send_audio(chat, fid, caption=cap or None),
    "voice": lambda bot, chat, fid, cap: bot.send_voice(chat, fid, caption=cap or None),
    "document": lambda bot, chat, fid, cap: bot.send_document(chat, fid, caption=cap or None),
}


async def auto_delete_minutes() -> int:
    if await DB.get_setting("auto_delete", "1") != "1":
        return 0
    try:
        return int(await DB.get_setting("auto_delete_minutes", "30"))
    except ValueError:
        return 30


async def schedule_auto_delete(chat_id: int, message_id: int):
    mins = await auto_delete_minutes()
    if mins <= 0:
        return 0
    delete_at = int(time.time()) + mins * 60
    await DB.schedule_deletion(chat_id, message_id, delete_at)
    return mins


async def send_file(bot: Bot, chat_id: int, file_row: dict) -> list[int]:
    """একটি ফাইল পাঠায়, Auto Delete শিডিউল করে। ফেরত দেয় message_id-গুলো।"""
    caption = file_row.get("caption") or file_row.get("file_name") or ""
    sender = SENDERS.get(file_row["file_type"], SENDERS["document"])
    msg = await sender(bot, chat_id, file_row["file_id"], caption)
    mins = await schedule_auto_delete(chat_id, msg.message_id)
    if mins:
        warn = await bot.send_message(
            chat_id,
            f"⚠️ আপনার ফাইলটি {mins} মিনিট পর স্বয়ংক্রিয়ভাবে ডিলিট হয়ে যাবে।",
        )
        await schedule_auto_delete(chat_id, warn.message_id)
    return [msg.message_id]


async def send_collection(bot: Bot, chat_id: int, collection: dict, files: list[dict]) -> list[int]:
    """Collection: ছবি/ভিডিও Media Group-এ, বাকিগুলো আলাদা আলাদা। সব মেসেজে Auto Delete।"""
    sent_ids: list[int] = []
    media: list = []
    media_files: list[dict] = []

    def flush_media():
        return media, media_files

    for f in files:
        cap = f.get("caption") or f.get("file_name") or ""
        if f["file_type"] == "photo":
            media.append(InputMediaPhoto(media=f["file_id"], caption=cap or None))
            media_files.append(f)
        elif f["file_type"] == "video":
            media.append(InputMediaVideo(media=f["file_id"], caption=cap or None))
            media_files.append(f)
        else:
            if media:
                msgs = await bot.send_media_group(chat_id, media)
                for m in msgs:
                    sent_ids.append(m.message_id)
                    await schedule_auto_delete(chat_id, m.message_id)
                media, media_files = [], []
            sent_ids += await send_file(bot, chat_id, f)
    if media:
        msgs = await bot.send_media_group(chat_id, media)
        for m in msgs:
            sent_ids.append(m.message_id)
            await schedule_auto_delete(chat_id, m.message_id)
    mins = await auto_delete_minutes()
    if mins and sent_ids:
        warn = await bot.send_message(
            chat_id, f"⚠️ আপনার ফাইলগুলো {mins} মিনিট পর স্বয়ংক্রিয়ভাবে ডিলিট হয়ে যাবে।")
        await schedule_auto_delete(chat_id, warn.message_id)
    return sent_ids


def refer_link(bot_username: str, kind: str, item_id: int) -> str:
    return f"https://t.me/{bot_username}?start={kind}_{item_id}"
