"""Admin File Upload — একক / একাধিক ফাইল, Media Group, Caption।

প্রবাহ: /admin → আপলোড → ফাইলগুলো পাঠান (ছবি/ভিডিও/অডিও/ভয়েস/PDF/ZIP/ডকুমেন্ট)
→ ✅ শেষ করুন → সাধারণ Caption/Description দিন → প্রতিটি ফাইলের আলাদা লিংক,
আর ২টির বেশি ফাইল হলে "📦 এই ফাইলগুলো এক লিংকে বানান" বাটন — এক চাপেই সব ফাইলের একটাই লিংক।
Media Group (অ্যালবাম): একই media_group_id-র ফাইলগুলো একসঙ্গে ধরা হয়।
"""
import asyncio
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from config import CONFIG
from database import DB
from services.delivery import refer_link

router = Router()

DONE_KB = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="✅ শেষ করুন / Done", callback_data="upload:done")],
    [InlineKeyboardButton(text="❌ বাতিল করুন", callback_data="upload:cancel")],
])


class UploadStates(StatesGroup):
    waiting_files = State()
    waiting_caption = State()


def _extract_file(message: Message):
    """মেসেজ থেকে (type, file_id, unique_id, name, size, mime) বের করে।"""
    if message.photo:
        p = message.photo[-1]
        return ("photo", p.file_id, p.file_unique_id, "photo.jpg", p.file_size or 0, "image/jpeg")
    if message.video:
        v = message.video
        return ("video", v.file_id, v.file_unique_id, v.file_name or "video.mp4",
                v.file_size or 0, v.mime_type or "video/mp4")
    if message.audio:
        a = message.audio
        return ("audio", a.file_id, a.file_unique_id, a.file_name or "audio.mp3",
                a.file_size or 0, a.mime_type or "audio/mpeg")
    if message.voice:
        v = message.voice
        return ("voice", v.file_id, v.file_unique_id, "voice.ogg",
                v.file_size or 0, "audio/ogg")
    if message.document:
        d = message.document
        return ("document", d.file_id, d.file_unique_id, d.file_name or "file",
                d.file_size or 0, d.mime_type or "")
    return None


@router.callback_query(F.data == "adm:upload")
async def upload_start(call: CallbackQuery, state: FSMContext):
    if not CONFIG.is_admin(call.from_user.id, call.from_user.username):
        await call.answer("⛔ আপনি অ্যাডমিন নন।", show_alert=True)
        return
    await state.set_state(UploadStates.waiting_files)
    await state.update_data(files=[], group_buffer={})
    await call.message.edit_text(
        "➕ ফাইল আপলোড করুন\n\n"
        "ছবি / ভিডিও / অডিও / ভয়েস / PDF / ZIP / ডকুমেন্ট — একটি বা একাধিক পাঠাতে পারেন।\n"
        "অ্যালবাম (একসঙ্গে একাধিক ছবি/ভিডিও) পাঠালেও চলবে।\n\n"
        "সব ফাইল পাঠানো শেষ হলে ✅ শেষ করুন চাপুন।",
        reply_markup=DONE_KB)
    await call.answer()


@router.message(UploadStates.waiting_files,
                F.photo | F.video | F.audio | F.voice | F.document)
async def upload_collect(message: Message, state: FSMContext):
    data = await state.get_data()
    files = data.get("files", [])
    extracted = _extract_file(message)
    if not extracted:
        return
    ftype, fid, fuid, name, size, mime = extracted
    # মেসেজের নিজের caption থাকলে সেটাই ফাইলের caption
    entry = {"type": ftype, "file_id": fid, "file_unique_id": fuid,
             "name": name, "size": size, "mime": mime,
             "caption": message.caption or ""}
    files.append(entry)
    await state.update_data(files=files)
    # Media Group-এর বাকি ফাইলগুলোর জন্য একটু অপেক্ষা করে একবারেই উত্তর দিই
    if message.media_group_id:
        await asyncio.sleep(1.2)
        data = await state.get_data()
        if len(data.get("files", [])) != len(files):
            return  # আরও ফাইল আসছে
    await message.answer(
        f"📥 সংগ্রহ হয়েছে: {len(files)}টি ফাইল। আরও পাঠাতে পারেন, অথবা শেষ করুন।",
        reply_markup=DONE_KB)


@router.callback_query(F.data == "upload:done")
async def upload_done(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    files = data.get("files", [])
    if not files:
        await call.answer("⚠️ প্রথমে অন্তত একটি ফাইল পাঠান।", show_alert=True)
        return
    await state.set_state(UploadStates.waiting_caption)
    await call.message.edit_text(
        f"📝 {len(files)}টি ফাইলের জন্য একটি সাধারণ Caption / Description লিখুন।\n"
        "না চাইলে `skip` লিখুন।")
    await call.answer()


@router.message(UploadStates.waiting_caption, F.text)
async def upload_caption(message: Message, state: FSMContext):
    data = await state.get_data()
    files = data.get("files", [])
    desc = "" if message.text.strip().lower() == "skip" else message.text.strip()
    bot_username = (await message.bot.me()).username
    lines = []
    batch_ids = []
    for entry in files:
        fid, existed = await DB.add_file(
            file_id=entry["file_id"], file_unique_id=entry["file_unique_id"],
            file_type=entry["type"], file_name=entry["name"],
            caption=entry["caption"] or desc, description=desc,
            file_size=entry["size"], mime_type=entry["mime"],
            uploaded_by=message.from_user.id)
        batch_ids.append(fid)
        link = refer_link(bot_username, "file", fid)
        mark = "♻️ আগেই ছিল" if existed else "✅ নতুন"
        lines.append(f"{mark} — {entry['name']} ({entry['type']})\n🔗 {link}")
    await state.clear()
    # ২টির বেশি ফাইল হলে এক লিংকে বানানোর বাটন দেখাও; আর সবসময়
    # "⭐ #1 PANEL-এ যোগ করুন" বাটন — ফাইলগুলো লিংকের জন্য নিলে প্যানেলে
    # আসবে না, এই বাটন চাপলেই শুধু প্রিমিয়াম প্যানেলে যোগ হবে।
    rows = []
    if len(batch_ids) >= 2:
        rows.append([InlineKeyboardButton(text="📦 এই ফাইলগুলো এক লিংকে বানান",
                                          callback_data="upload:bundle")])
    panel_cb = "upload:add_panel:" + ",".join(map(str, batch_ids))
    if len(panel_cb.encode()) <= 60:
        rows.append([InlineKeyboardButton(text="⭐ এই ফাইলগুলো #1 PANEL-এ যোগ করুন",
                                          callback_data=panel_cb)])
    else:  # অনেক ফাইল হলে আইডি বাটনে ধরবে না — ব্যাচ ডিকশনারি থেকে নেবে
        rows.append([InlineKeyboardButton(text="⭐ এই ফাইলগুলো #1 PANEL-এ যোগ করুন",
                                          callback_data="upload:add_panel")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows) if rows else None
    sent = await message.answer("✅ আপলোড সম্পন্ন!\n\n" + "\n\n".join(lines), reply_markup=kb)
    if kb is not None:
        from admin.collections import LAST_UPLOAD_BATCH
        LAST_UPLOAD_BATCH[(message.from_user.id, sent.message_id)] = batch_ids
        if len(LAST_UPLOAD_BATCH) > 20:  # পুরনো এন্ট্রি ছেঁটে ফেলি
            for k in list(LAST_UPLOAD_BATCH)[:len(LAST_UPLOAD_BATCH) - 20]:
                LAST_UPLOAD_BATCH.pop(k, None)


@router.callback_query(F.data.startswith("upload:add_panel"))
async def add_panel_last_upload(call: CallbackQuery):
    """আপলোড শেষের মেসেজের বাটন — এইমাত্র আপলোড করা ফাইলগুলো #1 PANEL-এ যোগ করুন।"""
    if not CONFIG.is_admin(call.from_user.id, call.from_user.username):
        await call.answer("⛔ আপনি অ্যাডমিন নন।", show_alert=True)
        return
    parts = call.data.split(":", 2)
    if len(parts) == 3 and parts[2]:
        ids = [int(x) for x in parts[2].split(",") if x.isdigit()]
    else:
        from admin.collections import LAST_UPLOAD_BATCH
        ids = LAST_UPLOAD_BATCH.get((call.from_user.id, call.message.message_id), [])
    if not ids:
        await call.answer("⚠️ ফাইলের তালিকা পাওয়া যায়নি।", show_alert=True)
        return
    for fid in ids:
        await DB.set_file_in_panel(fid, True)
    # বাটনটি সরিয়ে দাও — আবার চাপলে ডুপ্লিকেট হবে না; এক লিংকের বাটন থাকলে থাকবে
    kb = call.message.reply_markup
    rows = [[b for b in row if not (b.callback_data or "").startswith("upload:add_panel")]
            for row in (kb.inline_keyboard if kb else [])]
    rows = [r for r in rows if r]
    await call.message.edit_reply_markup(
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows) if rows else None)
    await call.answer(f"⭐ {len(ids)}টি ফাইল #1 PANEL-এ যোগ করা হয়েছে।")


@router.callback_query(F.data == "upload:cancel")
async def upload_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("❌ আপলোড বাতিল করা হয়েছে।")
    await call.answer()
