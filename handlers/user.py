"""ব্যবহারকারীর হ্যান্ডলার: /start, Force Join, Main Menu, Deep Link, Panel।"""
import html
import time
from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command, StateFilter
from config import CONFIG
from database import DB
from keyboards.main import (main_menu_kb, free_panel_kb, owner_kb, file_list_kb,
                            normalize_menu_text, BTN_PANEL, BTN_FREE, BTN_OWNER,
                            BTN_ADMIN)
from admin.panel import _panel as show_admin_panel
from keyboards.force_join import force_join_kb
from services.force_join import not_joined_channels
from services.delivery import send_file, send_collection

router = Router()

# Verify-এর আগে আসা deep link এখানে রাখা হয় (user_id -> "file_12")
PENDING_DEEP_LINK: dict[int, str] = {}

async def _all_force_join_kb():
    """Force Join-এর বাটনে সবসময় সব চালু চ্যানেল দেখাও — শুধু না-জয়েন
    করাগুলো নয়। গেট (দেখাবে কি না) ঠিক করে missing লিস্ট, কিন্তু বাটনে
    দুটো চ্যানেলই থাকবে, যাতে ইউজার মেইন চ্যানেলটাও দেখতে পায়।"""
    channels = await DB.list_channels(only_enabled=True)
    return force_join_kb(channels)


async def _show_force_join(message: Message, missing: list):
    try:
        await message.answer(
            "আমাদের BOT এর প্রিমিয়াম এক্সেস নেওয়ার জন্য নিচে থাকার চ্যানেলে জয়েন করতে হবে !",
            reply_markup=await _all_force_join_kb(),
        )
    except Exception:
        # Join বাটন বানাতে সমস্যা হলেও Verify বাটনটা থাকুক, যাতে ব্যবহারকারী আটকে না যায়
        await message.answer(
            "আমাদের BOT এর প্রিমিয়াম এক্সেস নেওয়ার জন্য নিচে থাকার চ্যানেলে জয়েন করতে হবে !",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ Verify Join / যাচাই করুন", callback_data="verify_join")]
            ]),
        )


async def _handle_deep_link(message: Message, arg: str):
    """ /start file_12 / collection_5 — ধাপ: শনাক্ত → Force Join → Sharing → মেয়াদ → পাঠানো।"""
    bot = message.bot
    if await DB.is_banned(message.from_user.id):
        await message.answer("⛔ আপনি এই বট ব্যবহার থেকে ব্লক করা হয়েছেন।")
        return
    missing = await not_joined_channels(bot, message.from_user.id)
    if missing:
        # জয়েনের পর Verify চাপলে deep link-টি আবার চালাতে হবে — arg সংরক্ষণ করি
        PENDING_DEEP_LINK[message.from_user.id] = arg
        await _show_force_join(message, missing)
        return
    await _deliver_deep_link(message, arg)


async def _deliver_deep_link(message: Message, arg: str):
    bot = message.bot
    bot_username = (await bot.me()).username
    kind, _, raw_id = arg.partition("_")
    if not raw_id.isdigit():
        await message.answer("⚠️ লিংকটি সঠিক নয়।", reply_markup=main_menu_kb(message.from_user))
        return
    item_id = int(raw_id)

    # 1) File Sharing যাচাই
    if await DB.get_setting("file_sharing", "0") != "1":
        await message.answer(
            "🚫 বর্তমানে File Sharing বন্ধ রয়েছে।\nঅ্যাডমিন চালু করলে আপনি ফাইল সংগ্রহ করতে পারবেন।",
            reply_markup=main_menu_kb(message.from_user))
        return

    if kind == "file":
        f = await DB.get_file(item_id)
        if not f:
            await message.answer("⌛ এই লিংকটির মেয়াদ শেষ হয়ে গেছে অথবা ফাইলটি মুছে ফেলা হয়েছে।",
                                 reply_markup=main_menu_kb(message.from_user))
            return
        if f.get("expires_at") and f["expires_at"] < time.time():
            await message.answer("⌛ এই ফাইলের মেয়াদ শেষ হয়ে গেছে।", reply_markup=main_menu_kb(message.from_user))
            return
        await DB.log_download(message.from_user.id, "file", file_id=item_id)
        await send_file(bot, message.chat.id, f)
        await message.answer("✅ ফাইলটি উপরে পাঠানো হয়েছে।", reply_markup=main_menu_kb(message.from_user))
    elif kind == "collection":
        coll, files = await DB.get_collection(item_id)
        if not coll or not files:
            await message.answer("⌛ এই লিংকটির মেয়াদ শেষ হয়ে গেছে অথবা Collection-টি মুছে ফেলা হয়েছে।",
                                 reply_markup=main_menu_kb(message.from_user))
            return
        await DB.log_download(message.from_user.id, "collection", collection_id=item_id)
        await send_collection(bot, message.chat.id, coll, files)
        await message.answer(f"✅ Collection '{coll['title']}' — {len(files)}টি ফাইল পাঠানো হয়েছে।",
                             reply_markup=main_menu_kb(message.from_user))
    else:
        await message.answer("⚠️ লিংকটি সঠিক নয়।", reply_markup=main_menu_kb(message.from_user))


@router.message(CommandStart())
async def cmd_start(message: Message):
    user = message.from_user
    await DB.upsert_user(user.id, user.username, user.first_name)
    if await DB.is_banned(user.id):
        await message.answer("⛔ আপনি এই বট ব্যবহার থেকে ব্লক করা হয়েছেন।")
        return
    arg = (message.text or "").split(maxsplit=1)
    deep = arg[1].strip() if len(arg) > 1 else ""
    if deep.startswith(("file_", "collection_")):
        await _handle_deep_link(message, deep)
        return
    # জয়েন করা থাকলে সরাসরি মেনু — শুধু কোনো চ্যানেলে জয়েন বাকি থাকলেই
    # Force Join দেখাও। fresh=True: এইমাত্র জয়েন করে /start দিলেও যাতে
    # পুরনো ক্যাশের জন্য আবার প্রম্পট না দেখায়।
    if await DB.get_setting("force_join", "1") == "1":
        channels = await DB.list_channels(only_enabled=True)
        if channels:
            missing = await not_joined_channels(message.bot, user.id, fresh=True)
            if missing:
                await _show_force_join(message, missing)
                return
    await message.answer(
        "<b>আপনার Join Status Verified!\n\n"
        "এখন আপনার পছন্দমতো অপশন বেছে নিন ✅</b>",
        reply_markup=main_menu_kb(user), parse_mode="HTML")


@router.callback_query(F.data == "verify_join")
async def verify_join(call: CallbackQuery):
    user = call.from_user
    await DB.upsert_user(user.id, user.username, user.first_name)
    # fresh=True: ইউজার এইমাত্র জয়েন করে Verify চাপতে পারে — ক্যাশের
    # পুরনো ফলে তখন ভুল করে "জয়েন হয়নি" দেখাতো।
    missing = await not_joined_channels(call.bot, user.id, fresh=True)
    if missing:
        await call.answer("❌ এখনো সব চ্যানেলে জয়েন হয়নি!", show_alert=True)
        try:
            # শুধু যে চ্যানেলে জয়েন বাকি, সেটাই + নিচে Verify বাটন আবার দেখাও
            names = ", ".join(ch[2] for ch in missing)
            await call.message.edit_text(
                f"⚠️ আপনি এখনো {names} চ্যানেলে জয়েন করেননি।\n"
                "নিচের বাটনে জয়েন করে আবার Verify করুন।",
                reply_markup=force_join_kb(missing))
        except TelegramBadRequest:
            # মেসেজে আগেই একই লেখা আছে (দুবার Verify চাপলে) — সমস্যা নেই
            pass
        return
    await call.answer("✅ জয়েন সম্পন্ন!")
    # জয়েনের আগে কোনো deep link থাকলে এখন সেটি পাঠাও
    pending = PENDING_DEEP_LINK.pop(user.id, None)
    # জয়েন হয়ে গেলে Force Join-এর মেসেজটি মুছে দাও — নিচে শুধু মেনু থাকবে
    try:
        await call.message.delete()
    except Exception:
        pass
    # Welcome মেসেজ পুরো মুছে দেওয়া হয়েছে — শুধু মেনু আসবে
    name = html.escape(user.full_name or user.first_name or "ইউজার")
    await call.message.answer(
        f"<b>🕶️ অভিনন্দন {name} ! 🕶️\n\n"
        f"আপনি আমাদের প্রিমিয়াম ইউজার!\n\n"
        f"নিচে থেকে আপনার পছন্দের অপশনটি বেছে নিন ✅</b>",
        reply_markup=main_menu_kb(user), parse_mode="HTML")
    if pending:
        await _deliver_deep_link(call.message, pending)


@router.message(Command("menu"))
async def cmd_menu(message: Message):
    missing = await not_joined_channels(message.bot, message.from_user.id, fresh=True)
    if missing:
        await _show_force_join(message, missing)
        return
    await message.answer(
        "<b>আপনার Join Status Verified!\n\n"
        "এখন আপনার পছন্দমতো অপশন বেছে নিন ✅</b>",
        reply_markup=main_menu_kb(message.from_user), parse_mode="HTML")


@router.message(F.text, StateFilter(None))
async def menu_handler(message: Message):
    # StateFilter(None): অ্যাডমিন FSM-এ (আপলোড/ব্রডকাস্ট/চ্যানেল যোগ) থাকলে
    # এই হ্যান্ডলার টেক্সটটি খেয়ে ফেলবে না — সংশ্লিষ্ট FSM হ্যান্ডলার পাবে।
    user = message.from_user
    await DB.upsert_user(user.id, user.username, user.first_name)
    if await DB.is_banned(user.id):
        await message.answer("⛔ আপনি এই বট ব্যবহার থেকে ব্লক করা হয়েছেন।")
        return
    missing = await not_joined_channels(message.bot, user.id)
    if missing:
        await _show_force_join(message, missing)
        return
    action = normalize_menu_text(message.text or "")

    if action == BTN_ADMIN:
        # প্রাইভেট বোতাম — শুধু অ্যাডমিনই চাপতে পারবে (বোতামটি অ্যাডমিন ছাড়া
        # কারো মেনুতে দেখাই যায় না; হাতে লিখে পাঠালেও এখানে আটকে যাবে)
        if not CONFIG.is_admin(user.id, user.username):
            await message.answer("⛔ এই বোতামটি শুধুমাত্র অ্যাডমিনদের জন্য।",
                                 reply_markup=main_menu_kb(user))
            return
        await show_admin_panel(message)
    elif action == BTN_PANEL:
        if await DB.get_setting("file_sharing", "0") != "1":
            await message.answer(
                "🚫 বর্তমানে File Sharing বন্ধ রয়েছে।\nঅ্যাডমিন চালু করলে আপনি ফাইল সংগ্রহ করতে পারবেন।",
                reply_markup=main_menu_kb(user))
            return
        files = await DB.list_panel_files()
        if not files:
            await message.answer("📁 Pᴀɴᴇʟ এখনো খালি। অ্যাডমিন শীঘ্রই ফাইল যোগ করবেন।",
                                 reply_markup=main_menu_kb(user))
            return
        await message.answer("📁 Pᴀɴᴇʟ — একটি ফাইল বেছে নিন:",
                             reply_markup=file_list_kb(files))
    elif action == BTN_FREE:
        await message.answer(
            f"🆓 Fʀᴇᴇ Pᴀɴᴇʟ\n\nচ্যানেলে যেতে নিচের বাটনে ক্লিক করুন:\n{CONFIG.free_channel_link}",
            reply_markup=free_panel_kb())
    elif action == BTN_OWNER:
        await message.answer(
            f"👤 Oᴡɴᴇʀ Iᴅ\n\nডিরেক্ট মেসেজ করতে নিচের বাটনে ক্লিক করুন:\n@{CONFIG.owner_username}",
            reply_markup=owner_kb())
    # অন্য কোনো টেক্সট হলে কিছু করি না — অপ্রয়োজনীয় উত্তর এড়াতে


@router.callback_query(F.data.startswith("getfile:"))
async def get_file_cb(call: CallbackQuery):
    fid = int(call.data.split(":")[1])
    if await DB.get_setting("file_sharing", "0") != "1":
        await call.answer("🚫 File Sharing বন্ধ রয়েছে।", show_alert=True)
        return
    missing = await not_joined_channels(call.bot, call.from_user.id)
    if missing:
        await call.answer("প্রথমে চ্যানেলে জয়েন করুন!", show_alert=True)
        await call.message.answer("🔐 প্রথমে চ্যানেলে জয়েন করুন:",
                                  reply_markup=await _all_force_join_kb())
        return
    f = await DB.get_file(fid)
    if not f:
        await call.answer("⌛ ফাইলটি পাওয়া যায়নি / মেয়াদ শেষ।", show_alert=True)
        return
    await call.answer()
    await DB.log_download(call.from_user.id, "file", file_id=fid)
    await send_file(call.bot, call.message.chat.id, f)
