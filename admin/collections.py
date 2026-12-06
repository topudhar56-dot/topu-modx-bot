"""Collection তৈরি — একাধিক ফাইল বেছে নিয়ে একটি লিংক।

দুই পথে বানানো যায়:
1) Admin Panel → "📦 ২-৩টি ফাইল এক লিংকে বানান" → ফাইল বেছে নিন → Title দিন।
2) ফাইল আপলোড শেষে "📦 এই ফাইলগুলো এক লিংকে বানান" বাটন — এক চাপেই
   এইমাত্র আপলোড করা ফাইলগুলোর একটাই লিংক (upload:bundle)।
"""
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from config import CONFIG
from database import DB
from keyboards.admin import back_kb
from services.delivery import refer_link

router = Router()

# আপলোড শেষে "এক লিংকে বানান" বাটনের জন্য: (admin_id, মেসেজ_id) -> [file_id, ...]
# মেসেজ_id দিয়ে চাবি বানানো হয়, যাতে পুরনো মেসেজের বাটন ভুল ব্যাচ না ধরে।
LAST_UPLOAD_BATCH: dict[tuple[int, int], list[int]] = {}


class CollectionStates(StatesGroup):
    picking = State()
    waiting_title = State()


@router.callback_query(F.data == "adm:make_collection")
async def make_collection_start(call: CallbackQuery, state: FSMContext):
    if not CONFIG.is_admin(call.from_user.id, call.from_user.username):
        await call.answer("⛔ আপনি অ্যাডমিন নন।", show_alert=True)
        return
    files = await DB.list_files()
    if len(files) < 2:
        # শুধু toast দিলে মনে হয় কিছুই হয়নি — তাই পরিষ্কার মেসেজ দেখাও
        await call.message.edit_text(
            "⚠️ Collection বানাতে অন্তত ২টি ফাইল লাগবে।\n\n"
            "আগে Admin Panel থেকে '➕ নতুন ফাইল আপলোড করুন' দিয়ে ২-৩টি ফাইল আপলোড করুন, তারপর আবার চেষ্টা করুন।",
            reply_markup=back_kb())
        await call.answer()
        return
    await state.set_state(CollectionStates.picking)
    await state.update_data(picked=[])
    await call.message.edit_text(
        "📦 ২-৩টি ফাইল এক লিংকে বানান\n\nফাইলগুলোতে ট্যাপ করে বেছে নিন, তারপর ✅ তৈরি করুন চাপুন।",
        reply_markup=_pick_kb(files, []))
    await call.answer()


@router.callback_query(F.data == "upload:bundle")
async def bundle_last_upload(call: CallbackQuery, state: FSMContext):
    """আপলোড শেষের মেসেজের বাটন — এইমাত্র আপলোড করা ফাইলগুলো এক লিংকে বানান।"""
    if not CONFIG.is_admin(call.from_user.id, call.from_user.username):
        await call.answer("⛔ আপনি অ্যাডমিন নন।", show_alert=True)
        return
    key = (call.from_user.id, call.message.message_id)
    ids = LAST_UPLOAD_BATCH.pop(key, [])
    if len(ids) < 2:
        await call.answer("⚠️ এই ব্যাচে ২টি ফাইলের কম আছে।", show_alert=True)
        return
    await state.clear()
    title = f"Collection — {len(ids)}টি ফাইল"
    cid = await DB.create_collection(title, "", call.from_user.id, ids)
    bot_username = (await call.bot.me()).username
    # পুরনো মেসেজ থেকে বাটন সরিয়ে দিই — আবার চাপলে ডুপ্লিকেট Collection হবে না
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await call.message.answer(
        f"✅ এক লিংকে {len(ids)}টি ফাইল বানানো হয়েছে!\n\n"
        f"📦 {title}\n🔗 {refer_link(bot_username, 'collection', cid)}\n\n"
        "এই এক লিংকে ক্লিক করলেই ব্যবহারকারী সব ফাইল একসঙ্গে পাবে।",
        reply_markup=back_kb())
    await call.answer()


def _pick_kb(files, picked):
    rows = []
    for f in files:
        mark = "✅ " if f["id"] in picked else ""
        rows.append([InlineKeyboardButton(
            text=f"{mark}{f.get('file_name') or f.get('caption') or 'File'} ({f['file_type']})",
            callback_data=f"coll:pick:{f['id']}")])
    rows.append([InlineKeyboardButton(text="✅ Collection তৈরি করুন", callback_data="coll:done")])
    rows.append([InlineKeyboardButton(text="🔙 Admin Panel", callback_data="adm:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data.startswith("coll:pick:"), CollectionStates.picking)
async def pick_toggle(call: CallbackQuery, state: FSMContext):
    fid = int(call.data.split(":")[2])
    data = await state.get_data()
    picked = data.get("picked", [])
    if fid in picked:
        picked.remove(fid)
    else:
        picked.append(fid)
    await state.update_data(picked=picked)
    await call.message.edit_reply_markup(reply_markup=_pick_kb(await DB.list_files(), picked))
    await call.answer()


@router.callback_query(F.data == "coll:done", CollectionStates.picking)
async def pick_done(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    picked = data.get("picked", [])
    if len(picked) < 2:
        await call.answer("⚠️ অন্তত ২টি ফাইল বেছে নিন।", show_alert=True)
        return
    await state.set_state(CollectionStates.waiting_title)
    await call.message.edit_text(f"📦 {len(picked)}টি ফাইল বাছা হয়েছে।\nCollection-এর একটি নাম/Title লিখুন:")
    await call.answer()


@router.message(CollectionStates.waiting_title, F.text)
async def collection_title(message: Message, state: FSMContext):
    data = await state.get_data()
    picked = data.get("picked", [])
    title = message.text.strip()
    cid = await DB.create_collection(title, "", message.from_user.id, picked)
    bot_username = (await message.bot.me()).username
    await state.clear()
    await message.answer(
        f"✅ Collection তৈরি হয়েছে!\n\n📦 {title} — {len(picked)}টি ফাইল\n"
        f"🔗 {refer_link(bot_username, 'collection', cid)}\n\n"
        "এই লিংকে ক্লিক করলে ব্যবহারকারী সব ফাইল একসঙ্গে পাবে।")
