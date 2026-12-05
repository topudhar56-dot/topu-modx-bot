"""Force Join — Join + Verify বাটন"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def _join_url(chat_id: int, username: str | None, invite_link: str | None) -> str | None:
    """Join বাটনের জন্য বৈধ URL বানাও।

    Telegram অবৈধ URL-সহ বাটন পেলে পুরো মেসেজটাই ফিরিয়ে দেয়
    (Bad Request) — তখন ব্যবহারকারী welcome পেলেও force-join / মেনু কিছুই
    পায় না। তাই: বৈধ https লিংক থাকলে সেটাই; না থাকলে @username থেকে
    t.me লিংক; তাও না থাকলে প্রাইভেট চ্যানেলের t.me/c/ ফরম্যাট।
    """
    link = (invite_link or "").strip()
    if link.startswith("http://") or link.startswith("https://"):
        return link
    if username:
        return f"https://t.me/{username.lstrip('@')}"
    if chat_id:
        cid = str(abs(int(chat_id)))
        if cid.startswith("100"):
            cid = cid[3:]
        return f"https://t.me/c/{cid}"
    return None


def force_join_kb(channels: list) -> InlineKeyboardMarkup:
    rows = []
    for _id, chat_id, title, username, invite_link, _enabled in channels:
        url = _join_url(chat_id, username, invite_link)
        if url:
            # #1 MODX গ্রুপ (-1005651587741) Force Join-এ "backup channel" নামে দেখাবে
            label = "backup channel" if chat_id == -1005651587741 else (title or "Channel")
            rows.append([InlineKeyboardButton(text=f"📢 Join {label}", url=url)])
    rows.append([InlineKeyboardButton(text="✅ Verify Join / যাচাই করুন", callback_data="verify_join")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
