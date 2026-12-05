"""Force Join — Join + Verify বাটন"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def force_join_kb(channels: list) -> InlineKeyboardMarkup:
    rows = []
    for _id, chat_id, title, username, invite_link, _enabled in channels:
        url = invite_link or (f"https://t.me/{username}" if username else None)
        if url:
            rows.append([InlineKeyboardButton(text=f"📢 Join {title or 'Channel'}", url=url)])
    rows.append([InlineKeyboardButton(text="✅ Verify Join / যাচাই করুন", callback_data="verify_join")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
