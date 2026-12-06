"""Admin Panel — Inline Keyboard (শুধু অ্যাডমিন)"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def _dot(on: bool) -> str:
    """🟢 = ফিচারটি চালু / ব্যবহারের জন্য প্রস্তুত, 🔴 = বন্ধ / এখনো কিছু নেই।"""
    return "🟢" if on else "🔴"


def admin_panel_kb(settings: dict, status: dict | None = None) -> InlineKeyboardMarkup:
    fj_on = settings.get("force_join") == "1"
    fs_on = settings.get("file_sharing") == "1"
    ad_on = settings.get("auto_delete") == "1"
    mins = settings.get("auto_delete_minutes", "30")
    # status না দিলে সব ফিচার প্রস্তুত ধরা হয় (শুধু _panel-ই status দেয়)
    st = status or {}
    n_channels = st.get("channels", 1)
    n_files = st.get("files", 1)
    n_colls = st.get("collections", 1)
    n_users = st.get("users", 1)
    fj = "ON" if fj_on else "OFF"
    fs = "ON" if fs_on else "OFF"
    ad = "ON" if ad_on else "OFF"
    # বাটন জোড়ায় জোড়ায়: প্রতি সারিতে ২টি করে বাটন
    # প্রতিটি বাটনের শুরুতে 🟢/🔴 — এক নজরে বোঝা যাবে কোন ফিচার চালু, কোনটা বন্ধ
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{_dot(fj_on)} ➕ Force Join চ্যানেল যোগ করুন", callback_data="adm:add_channel"),
         InlineKeyboardButton(text=f"{_dot(n_channels > 0)} ➖ Force Join চ্যানেল বাদ দিন", callback_data="adm:del_channel")],
        [InlineKeyboardButton(text=f"{_dot(n_channels > 0)} 📋 সব Force Join চ্যানেল দেখুন", callback_data="adm:list_channels"),
         InlineKeyboardButton(text=f"{_dot(fj_on)} 🔀 Force Join চালু/বন্ধ (এখন: {fj})", callback_data="adm:toggle_fj")],
        [InlineKeyboardButton(text=f"{_dot(fs_on)} ➕ নতুন ফাইল আপলোড করুন", callback_data="adm:upload"),
         InlineKeyboardButton(text=f"{_dot(n_files > 0)} 📁 আপলোড করা ফাইল দেখুন", callback_data="adm:list_files")],
        [InlineKeyboardButton(text=f"{_dot(n_files > 0)} 🗑️ ফাইল ডিলিট করুন", callback_data="adm:del_file"),
         InlineKeyboardButton(text=f"{_dot(n_files > 0)} 🔗 ফাইলের লিংক তৈরি করুন", callback_data="adm:file_links")],
        [InlineKeyboardButton(text=f"{_dot(n_files > 0)} 📦 ২-৩টি ফাইল এক লিংকে বানান", callback_data="adm:make_collection"),
         InlineKeyboardButton(text=f"{_dot(n_colls > 0)} 📦 Collection দেখুন / ডিলিট করুন", callback_data="adm:list_collections")],
        [InlineKeyboardButton(text=f"{_dot(fs_on)} 🔀 File Sharing চালু/বন্ধ (এখন: {fs})", callback_data="adm:toggle_fs"),
         InlineKeyboardButton(text=f"{_dot(ad_on)} ⏱️ Auto Delete সময়: {mins} মিনিট", callback_data="adm:ad_time")],
        [InlineKeyboardButton(text=f"{_dot(ad_on)} 🔀 Auto Delete চালু/বন্ধ (এখন: {ad})", callback_data="adm:toggle_ad"),
         InlineKeyboardButton(text="🟢 📊 বটের পরিসংখ্যান দেখুন", callback_data="adm:stats")],
        [InlineKeyboardButton(text=f"{_dot(n_users > 0)} 📣 সকল ব্যবহারকারীকে মেসেজ পাঠান", callback_data="adm:broadcast"),
         InlineKeyboardButton(text=f"{_dot(n_users > 0)} 👥 ব্যবহারকারী ব্যবস্থাপনা", callback_data="adm:users")],
        [InlineKeyboardButton(text="🟢 💾 Database Backup নিন", callback_data="adm:backup"),
         InlineKeyboardButton(text="🟢 ⚙️ বটের অন্যান্য সেটিংস", callback_data="adm:settings")],
    ])


def back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")]
    ])


def ad_time_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="5 মিনিট", callback_data="adm:ad_set:5"),
         InlineKeyboardButton(text="10 মিনিট", callback_data="adm:ad_set:10")],
        [InlineKeyboardButton(text="30 মিনিট", callback_data="adm:ad_set:30"),
         InlineKeyboardButton(text="60 মিনিট", callback_data="adm:ad_set:60")],
        [InlineKeyboardButton(text="120 মিনিট", callback_data="adm:ad_set:120"),
         InlineKeyboardButton(text="✏️ নিজের মতো মিনিট লিখুন", callback_data="adm:ad_custom")],
        [InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")],
    ])
