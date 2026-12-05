"""Main Menu — Reply Keyboard (ব্যবহারকারীর জন্য)"""
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from config import CONFIG

BTN_PANEL = "#𝟷 Pᴀɴᴇʟ M𝙾𝙳𝚇"
BTN_FREE = "Fʀᴇᴇ Pᴀɴᴇʟ"
BTN_OWNER = "Oᴡɴᴇʀ Iᴅ"
BTN_ADMIN = "🛡️ ADMIN PANEL"


def main_menu_kb(user=None) -> ReplyKeyboardMarkup:
    # বাটন জোড়ায় জোড়ায়: Pᴀɴᴇʟ + Fʀᴇᴇ Pᴀɴᴇʟ এক সারিতে, Oᴡɴᴇʀ Iᴅ নিচে
    # ADMIN PANEL বোতামটি প্রাইভেট — শুধু অ্যাডমিনের মেনুতেই দেখা যায়
    rows = [
        [KeyboardButton(text=BTN_PANEL), KeyboardButton(text=BTN_FREE)],
        [KeyboardButton(text=BTN_OWNER)],
    ]
    if user is not None and CONFIG.is_admin(user.id, user.username):
        rows.append([KeyboardButton(text=BTN_ADMIN)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def free_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Join Channel / চ্যানেলে যান", url=CONFIG.free_channel_link)]
    ])


def owner_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Message Owner", url=f"https://t.me/{CONFIG.owner_username}")]
    ])


def file_list_kb(files: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text=f"📁 {f.get('file_name') or f.get('caption') or 'File'} ({f['file_type']})",
        callback_data=f"getfile:{f['id']}")] for f in files]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def normalize_menu_text(text: str) -> str:
    """ইউজার '#1 Pᴀɴᴇʟ' / '#𝟭 𝗢𝗪𝗡𝗘𝗥 𝗗𝗠' লিখলেও মেনু চিনবে।

    সতর্কতা: বাটনের অক্ষরগুলো stylized Unicode (Fʀᴇᴇ, Pᴀɴᴇʟ, Oᴡɴᴇʀ),
    তাই ASCII "free"/"panel" দিয়ে খুঁজলে মিলবে না। আগে হুবহু বাটনের
    টেক্সট মেলাও, তারপর stylized substring — আর Fʀᴇᴇ Pᴀɴᴇʟ-কে
    Pᴀɴᴇʟ ভেবে ভুল করা যাবে না, তাই Free-র যাচাই Panel-এর আগে।
    NFKD দিয়ে গাণিতিক bold অক্ষর (𝗢𝗪𝗡𝗘𝗥) ASCII-তে নামানো হয়।
    """
    import unicodedata
    raw = (text or "").strip()
    if raw in (BTN_FREE, BTN_PANEL, BTN_OWNER, BTN_ADMIN):
        return raw
    t = raw.lower()
    flat = unicodedata.normalize("NFKD", raw).lower()
    # ADMIN PANEL-এ "panel" শব্দ আছে — তাই Panel-এর যাচাইয়ের আগেই Admin ধরতে হবে
    if "admin" in t or "admin" in flat or "অ্যাডমিন" in t:
        return BTN_ADMIN
    if "fʀᴇᴇ" in t or "free" in t or "free" in flat or "ফ্রি" in t:
        return BTN_FREE
    if "oᴡɴᴇʀ" in t or "owner" in t or "owner" in flat or "ওনার" in t or "ওউনার" in t:
        return BTN_OWNER
    if "pᴀɴᴇʟ" in t or "panel" in t or "panel" in flat or "প্যানেল" in t:
        return BTN_PANEL
    return text
