"""Admin Panel — ৪টি ফোল্ডার (Join / ফাইল / সেটিংস / পরিসংখ্যান)।

শুধু CONFIG.is_admin() যাদের চেনে তারাই ব্যবহার করতে পারবে।
চ্যানেলে কোনো মেসেজ/ফাইল/নোটিফিকেশন পাঠানো হয় না — সব কাজ Private Chat-এ।
"""
import asyncio
import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from config import CONFIG
from database import DB
from keyboards.admin import (admin_panel_kb, back_kb, ad_time_kb,
                             join_menu_kb, files_menu_kb, settings_menu_kb, manage_menu_kb)
from services.delivery import refer_link

router = Router()


class AdminStates(StatesGroup):
    add_channel_id = State()
    add_channel_link = State()
    ad_custom_minutes = State()
    broadcast_text = State()
    broadcast_confirm = State()


def _is_admin(user) -> bool:
    return CONFIG.is_admin(user.id, user.username)


async def _panel(message_or_call, settings=None):
    settings = settings or await DB.get_all_settings()
    stats = await DB.stats()
    status = {
        "channels": stats.get("total_channels", 0),
        "files": stats.get("total_files", 0),
        "collections": stats.get("total_collections", 0),
        "users": stats.get("total_users", 0),
    }
    fj = "🟢 ON" if settings.get("force_join") == "1" else "🔴 OFF"
    fs = "🟢 ON" if settings.get("file_sharing") == "1" else "🔴 OFF"
    ad = "🟢 ON" if settings.get("auto_delete") == "1" else "🔴 OFF"
    text = ("🛠 Admin Panel\n\n"
            f"Force Join: {fj}\n"
            f"File Sharing: {fs}\n"
            f"Auto Delete: {ad} ({settings.get('auto_delete_minutes', '30')} মিনিট)\n\n"
            "🟢 = চালু / প্রস্তুত  •  🔴 = বন্ধ / খালি\n\n"
            "একটি ক্যাটাগরি বেছে নিন:")
    kb = admin_panel_kb(settings, status)
    if isinstance(message_or_call, CallbackQuery):
        await message_or_call.message.edit_text(text, reply_markup=kb)
    else:
        await message_or_call.answer(text, reply_markup=kb)


async def _submenu(call: CallbackQuery, menu: str):
    """ক্যাটাগরির সাব-মেনু (ফোল্ডার) দেখাও — ডটসহ নতুন স্ট্যাটাস।"""
    settings = await DB.get_all_settings()
    stats = await DB.stats()
    status = {
        "channels": stats.get("total_channels", 0),
        "files": stats.get("total_files", 0),
        "collections": stats.get("total_collections", 0),
        "users": stats.get("total_users", 0),
    }
    titles = {
        "join": "📢 Join অপশন\n\nForce Join চ্যানেল ও যাচাই সংক্রান্ত সব অপশন:",
        "files": "📁 ফাইল অপশন\n\nফাইল আপলোড, লিংক ও Collection সংক্রান্ত সব অপশন:",
        "settings": "⚙️ সেটিংস\n\nFile Sharing, Auto Delete ও অন্যান্য সেটিংস:",
        "manage": "📊 পরিসংখ্যান ও ব্যবহারকারী\n\nপরিসংখ্যান, Broadcast, ব্যবহারকারী ও Backup:",
    }
    kbs = {
        "join": join_menu_kb(settings, status),
        "files": files_menu_kb(settings, status),
        "settings": settings_menu_kb(settings),
        "manage": manage_menu_kb(status),
    }
    await call.message.edit_text(titles[menu], reply_markup=kbs[menu])


async def _panel_files_list(call: CallbackQuery):
    """⭐ প্রিমিয়াম প্যানেলের ফাইল তালিকা — ট্যাপ করলে ⭐/○ বদলাবে।"""
    files = await DB.list_files()
    if not files:
        await call.message.edit_text("📁 কোনো ফাইল নেই।", reply_markup=back_kb())
        return
    rows = [[InlineKeyboardButton(
        text=f"{'⭐' if f.get('in_panel') else '○'} {f.get('file_name') or f.get('caption') or 'File'}",
        callback_data=f"adm:panelfile:{f['id']}")] for f in files]
    rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
    await call.message.edit_text(
        "⭐ প্রিমিয়াম প্যানেলের ফাইল\n\n"
        "⭐ আছে — #1 PANEL-এ দেখাবে। ○ আছে — শুধু লিংকেই পাওয়া যাবে।\n"
        "বদলাতে ফাইলে ট্যাপ করুন:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


async def _back_to_menu(call: CallbackQuery, state: FSMContext):
    """টগল/ডিলিটের পর আগের ফোল্ডারে ফেরত যাও, না থাকলে Top Panel।"""
    menu = (await state.get_data()).get("panel_menu")
    if menu in ("join", "files", "settings", "manage"):
        await _submenu(call, menu)
    else:
        await _panel(call)


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not _is_admin(message.from_user):
        await message.answer("⛔ আপনি অ্যাডমিন নন।")
        return
    await _panel(message)


@router.callback_query(F.data == "adm:back")
async def adm_back(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await _panel(call)
    await call.answer()


async def _toggle(call: CallbackQuery, state: FSMContext, key: str, label: str):
    cur = await DB.get_setting(key, "0")
    new = "0" if cur == "1" else "1"
    await DB.set_setting(key, new)
    await call.answer(f"{label}: {'ON' if new == '1' else 'OFF'}")
    await _back_to_menu(call, state)


@router.callback_query(
    F.data.startswith("adm:")
    & ~F.data.startswith("adm:delch:")
    & ~F.data.startswith("adm:delfile:")
    & ~F.data.startswith("adm:delcoll:")
    & ~F.data.startswith("adm:ban:")
    & ~F.data.startswith("adm:make_collection")
    & ~F.data.startswith("adm:upload")
)
async def admin_callbacks(call: CallbackQuery, state: FSMContext):
    if not _is_admin(call.from_user):
        await call.answer("⛔ আপনি অ্যাডমিন নন।", show_alert=True)
        return
    action = call.data[4:]
    bot = call.bot
    bot_username = (await bot.me()).username

    if action.startswith("cat:"):
        menu = action[4:]
        if menu in ("join", "files", "settings", "manage"):
            await state.update_data(panel_menu=menu)
            await _submenu(call, menu)
        else:
            await _panel(call)
    elif action == "toggle_fj":
        await _toggle(call, state, "force_join", "Force Join")
    elif action == "toggle_fs":
        await _toggle(call, state, "file_sharing", "File Sharing")
    elif action == "toggle_ad":
        await _toggle(call, state, "auto_delete", "Auto Delete")
    elif action == "list_channels":
        chs = await DB.list_channels()
        if not chs:
            await call.message.edit_text("📋 কোনো Force Join চ্যানেল নেই।", reply_markup=back_kb())
        else:
            lines = [f"{'✅' if c[5] else '❌'} {c[2] or c[1]} — {c[1]}\n    {c[4] or ''}"
                     for c in chs]
            await call.message.edit_text("📋 Force Join চ্যানেল:\n\n" + "\n\n".join(lines),
                                         reply_markup=back_kb())
    elif action == "del_channel":
        chs = await DB.list_channels()
        if not chs:
            await call.answer("কোনো চ্যানেল নেই।", show_alert=True)
            return
        rows = [[InlineKeyboardButton(text=f"❌ {c[2] or c[1]}", callback_data=f"adm:delch:{c[0]}")]
                for c in chs]
        rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
        await call.message.edit_text("➖ কোন চ্যানেলটি বাদ দেবেন?",
                                     reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif action == "panel_files":
        await _panel_files_list(call)
    elif action.startswith("panelfile:"):
        fid = int(action.split(":")[1])
        f = await DB.get_file(fid)
        if f:
            await DB.set_file_in_panel(fid, not f.get("in_panel"))
            await call.answer("⭐ প্যানেলে যোগ করা হয়েছে।" if not f.get("in_panel")
                              else "○ প্যানেল থেকে সরানো হয়েছে।")
        await _panel_files_list(call)
    elif action == "list_files":
        files = await DB.list_files()
        if not files:
            await call.message.edit_text("📁 কোনো ফাইল নেই।", reply_markup=back_kb())
        else:
            lines = [f"{'⭐ ' if f.get('in_panel') else ''}{f['id']}. {f.get('file_name') or 'File'} ({f['file_type']})"
                     f" — ⬇️ {f['download_count']}\n🔗 {refer_link(bot_username, 'file', f['id'])}"
                     for f in files]
            await call.message.edit_text("📁 আপলোড করা ফাইল:\n\n" + "\n\n".join(lines),
                                         reply_markup=back_kb())
    elif action == "del_file":
        files = await DB.list_files()
        if not files:
            await call.answer("কোনো ফাইল নেই।", show_alert=True)
            return
        rows = [[InlineKeyboardButton(
            text=f"❌ {f.get('file_name') or f.get('caption') or 'File'}",
            callback_data=f"adm:delfile:{f['id']}")] for f in files]
        rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
        await call.message.edit_text("🗑️ কোন ফাইলটি ডিলিট করবেন?",
                                     reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif action == "file_links":
        files = await DB.list_files()
        if not files:
            await call.message.edit_text("📁 কোনো ফাইল নেই।", reply_markup=back_kb())
        else:
            lines = [f"{f['id']}. {f.get('file_name') or 'File'}\n🔗 {refer_link(bot_username, 'file', f['id'])}"
                     for f in files]
            await call.message.edit_text("🔗 ফাইলের লিংক:\n\n" + "\n\n".join(lines),
                                         reply_markup=back_kb())
    elif action == "list_collections":
        colls = await DB.list_collections()
        if not colls:
            await call.message.edit_text("📦 কোনো Collection নেই।", reply_markup=back_kb())
        else:
            rows = []
            lines = []
            for c in colls:
                lines.append(f"{c['id']}. {c['title']} — ⬇️ {c['download_count']}\n"
                             f"🔗 {refer_link(bot_username, 'collection', c['id'])}")
                rows.append([InlineKeyboardButton(text=f"❌ {c['title']}",
                                                  callback_data=f"adm:delcoll:{c['id']}")])
            rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
            await call.message.edit_text("📦 Collection:\n\n" + "\n\n".join(lines),
                                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif action == "ad_time":
        await call.message.edit_text("⏱️ Auto Delete সময় বেছে নিন (বর্তমান: "
                                     f"{await DB.get_setting('auto_delete_minutes', '30')} মিনিট):",
                                     reply_markup=ad_time_kb())
    elif action.startswith("ad_set:"):
        mins = action.split(":")[1]
        await DB.set_setting("auto_delete_minutes", mins)
        await call.answer(f"Auto Delete সময়: {mins} মিনিট")
        await _back_to_menu(call, state)
    elif action == "stats":
        s = await DB.stats()
        settings = await DB.get_all_settings()
        await call.message.edit_text(
            "📊 বটের পরিসংখ্যান\n\n"
            f"👥 মোট ব্যবহারকারী: {s['total_users']}\n"
            f"🟢 সক্রিয় (২৪ ঘণ্টা): {s['active_users_24h']}\n"
            f"📁 মোট ফাইল: {s['total_files']}\n"
            f"📦 মোট Collection: {s['total_collections']}\n"
            f"⬇️ মোট Download: {s['total_downloads']}\n"
            f"🔗 মোট Link Click: {s['total_link_clicks']}\n"
            f"📢 Force Join চ্যানেল: {s['total_channels']}\n"
            f"🚫 ব্লক করা ব্যবহারকারী: {s['banned_users']}\n\n"
            f"File Sharing: {'✅ ON' if settings.get('file_sharing') == '1' else '❌ OFF'}\n"
            f"Auto Delete: {'✅ ON' if settings.get('auto_delete') == '1' else '❌ OFF'}"
            f" ({settings.get('auto_delete_minutes', '30')} মিনিট)",
            reply_markup=back_kb())
    elif action == "users":
        users = await DB.list_users()
        if not users:
            await call.message.edit_text("👥 এখনো কোনো ব্যবহারকারী নেই।", reply_markup=back_kb())
        else:
            rows = []
            lines = []
            for uid, uname, fname, banned in users:
                lines.append(f"{'🚫' if banned else '👤'} {fname or ''} (@{uname or '—'}) — {uid}")
                rows.append([InlineKeyboardButton(
                    text=f"{'✅ Unban' if banned else '🚫 Ban'} {fname or uid}",
                    callback_data=f"adm:ban:{uid}:{'0' if banned else '1'}")])
            rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
            await call.message.edit_text("👥 ব্যবহারকারী (সর্বশেষ ৫০ জন):\n\n" + "\n".join(lines),
                                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    elif action == "backup":
        path = CONFIG.db_path
        if os.path.exists(path):
            await call.message.answer_document(
                FSInputFile(path), caption="💾 Database Backup — bot.db")
            await call.answer("Backup পাঠানো হয়েছে।")
        else:
            await call.answer("⚠️ Database ফাইল পাওয়া যায়নি।", show_alert=True)
    elif action == "settings":
        settings = await DB.get_all_settings()
        await call.message.edit_text(
            "⚙️ বটের সেটিংস\n\n"
            + "\n".join(f"• {k} = {v}" for k, v in sorted(settings.items()))
            + "\n\nপরিবর্তন করতে উপরের টগল বাটনগুলো ব্যবহার করুন।\n"
            "Owner: @TOPU_MODX\nFree Panel: https://t.me/+yhaM9PDQgPliZWE1",
            reply_markup=back_kb())
    elif action == "broadcast":
        await state.set_state(AdminStates.broadcast_text)
        await call.message.edit_text(
            "📣 সব ব্যবহারকারীকে পাঠানোর মেসেজটি লিখুন (টেক্সট)।\nবাতিল করতে /cancel লিখুন।")
    elif action == "ad_custom":
        await state.set_state(AdminStates.ad_custom_minutes)
        await call.message.edit_text("✏️ Auto Delete-এর জন্য মিনিট সংখ্যা লিখুন (যেমন: 45)।")
    elif action == "add_channel":
        await state.set_state(AdminStates.add_channel_id)
        await call.message.edit_text(
            "➕ চ্যানেলের ID পাঠান (যেমন: -1003484074696) অথবা @username পাঠান।\n"
            "বাতিল করতে /cancel লিখুন।")
    await call.answer()


@router.callback_query(F.data.startswith("adm:delch:"))
async def del_channel_cb(call: CallbackQuery, state: FSMContext):
    if not _is_admin(call.from_user):
        return
    await DB.remove_channel(int(call.data.split(":")[2]))
    await call.answer("✅ চ্যানেল বাদ দেওয়া হয়েছে।")
    await _back_to_menu(call, state)


@router.callback_query(F.data.startswith("adm:delfile:"))
async def del_file_cb(call: CallbackQuery, state: FSMContext):
    if not _is_admin(call.from_user):
        return
    await DB.delete_file(int(call.data.split(":")[2]))
    await call.answer("✅ ফাইল ডিলিট করা হয়েছে।")
    await _back_to_menu(call, state)


@router.callback_query(F.data.startswith("adm:delcoll:"))
async def del_coll_cb(call: CallbackQuery, state: FSMContext):
    if not _is_admin(call.from_user):
        return
    await DB.delete_collection(int(call.data.split(":")[2]))
    await call.answer("✅ Collection ডিলিট করা হয়েছে।")
    await _back_to_menu(call, state)


@router.callback_query(F.data.startswith("adm:ban:"))
async def ban_cb(call: CallbackQuery, state: FSMContext):
    if not _is_admin(call.from_user):
        return
    _, _, uid, ban = call.data.split(":")
    await DB.set_banned(int(uid), ban == "1")
    await call.answer("✅ আপডেট হয়েছে।")
    await _back_to_menu(call, state)


# ---------- FSM: চ্যানেল যোগ ----------
@router.message(AdminStates.add_channel_id, F.text)
async def add_channel_id(message: Message, state: FSMContext):
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ বাতিল করা হয়েছে।")
        return
    await state.update_data(new_channel_raw=message.text.strip())
    await state.set_state(AdminStates.add_channel_link)
    await message.answer("এবার চ্যানেলের Invite Link পাঠান (যেমন: https://t.me/+xxxx)।\nনা থাকলে `skip` লিখুন।")


@router.message(AdminStates.add_channel_link, F.text)
async def add_channel_link(message: Message, state: FSMContext):
    data = await state.get_data()
    raw = data.get("new_channel_raw", "")
    link = message.text.strip()
    if link.lower() == "skip":
        link = ""
    elif not (link.startswith("http://") or link.startswith("https://")):
        # ভুল লিংক (যেমন শুধু ID) ডাটাবেজে গেলে force-join বাটন ভেঙে যায় —
        # তখন সাধারণ ব্যবহারকারী welcome পেলেও আর কিছু পায় না। তাই এখানেই আটকাও।
        await message.answer(
            "⚠️ লিংকটি সঠিক নয় — https://t.me/... আকারের Invite Link পাঠান, অথবা `skip` লিখুন।")
        return
    try:
        chat_id = int(raw)
        username = ""
    except ValueError:
        chat_id = 0
        username = raw.lstrip("@")
        if chat_id == 0:
            # @username দিয়ে chat_id বের করার চেষ্টা
            try:
                chat = await message.bot.get_chat(f"@{username}")
                chat_id = chat.id
            except Exception:
                await message.answer("⚠️ চ্যানেলটি খুঁজে পাওয়া যায়নি। ID দিয়ে আবার চেষ্টা করুন।")
                await state.clear()
                return
    title = raw
    try:
        chat = await message.bot.get_chat(chat_id)
        title = chat.title or raw
        if not link and getattr(chat, "invite_link", None):
            link = chat.invite_link
    except Exception:
        pass
    ok = await DB.add_channel(chat_id, title, username, link)
    await state.clear()
    if ok:
        await message.answer(f"✅ চ্যানেল যোগ হয়েছে: {title}\nID: {chat_id}\nLink: {link or '—'}")
    else:
        await message.answer("⚠️ এই চ্যানেলটি আগেই যোগ করা আছে।")


# ---------- FSM: Auto Delete কাস্টম মিনিট ----------
@router.message(AdminStates.ad_custom_minutes, F.text)
async def ad_custom_minutes(message: Message, state: FSMContext):
    if not message.text.strip().isdigit() or int(message.text.strip()) <= 0:
        await message.answer("⚠️ সঠিক মিনিট সংখ্যা লিখুন (যেমন: 45)।")
        return
    await DB.set_setting("auto_delete_minutes", message.text.strip())
    await state.clear()
    await message.answer(f"✅ Auto Delete সময় নির্ধারণ হয়েছে: {message.text.strip()} মিনিট।")


# ---------- FSM: Broadcast ----------
@router.message(AdminStates.broadcast_text, F.text)
async def broadcast_text(message: Message, state: FSMContext):
    if message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("❌ Broadcast বাতিল করা হয়েছে।")
        return
    await state.update_data(broadcast_text=message.text)
    await state.set_state(AdminStates.broadcast_confirm)
    await message.answer(
        f"📣 এই মেসেজটি সব ব্যবহারকারীকে পাঠানো হবে:\n\n{message.text}\n\n"
        "নিশ্চিত করতে `yes` লিখুন, বাতিল করতে `no` লিখুন।")


@router.message(AdminStates.broadcast_confirm, F.text)
async def broadcast_confirm(message: Message, state: FSMContext):
    data = await state.get_data()
    text = data.get("broadcast_text", "")
    await state.clear()
    if message.text.strip().lower() != "yes":
        await message.answer("❌ Broadcast বাতিল করা হয়েছে।")
        return
    users = await DB.list_users(limit=10000)
    sent = failed = 0
    for uid, _u, _f, banned in users:
        if banned:
            continue
        try:
            await message.bot.send_message(uid, f"📣 {text}")
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)  # Telegram rate limit এড়াতে
    await message.answer(f"✅ Broadcast সম্পন্ন।\nসফল: {sent} জন\nব্যর্থ: {failed} জন")
