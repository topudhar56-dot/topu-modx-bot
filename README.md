# Telegram File Sharing Bot — Aiogram 3.x + SQLite

Owner: @TOPU_MODX | Bot: @TOPU_MODX_BOT

Force Join, Admin Panel (১৯টি অপশন), File Storage/Sharing, Collection,
File Sharing ON/OFF, Persistent Auto Delete — সবকিছু কার্যকর।

**গুরুত্বপূর্ণ:** বট কখনো আপনার চ্যানেলে কিছু পোস্ট করে না। সব ফাইল
ব্যবহারকারীর Private Chat-এ পাঠানো হয়। চ্যানেল শুধু Join Status যাচাইয়ের জন্য।

## ডিফল্ট সেটিংস
| সেটিং | ডিফল্ট |
|---|---|
| Force Join | ON |
| File Sharing | OFF |
| Auto Delete | ON |
| Auto Delete সময় | ৩০ মিনিট |

## ফাইল কাঠামো
```
main.py            # Entry point + Auto Delete scheduler চালু
config.py          # Env config (টোকেন কোডে নেই)
database.py        # SQLite: users, files, collections, settings, logs, deletions
handlers/user.py   # /start, Force Join, Main Menu, Deep Link, Panel
handlers/upload.py # Admin ফাইল আপলোড (একক/একাধিক/Media Group)
admin/panel.py     # Admin Panel — ১৯টি অপশন, Broadcast, Ban, Backup
admin/collections.py # Collection তৈরি
keyboards/         # Main Menu (Reply), Admin + Force Join (Inline)
services/          # force_join, delivery, auto_delete (DB-ভিত্তিক)
tests/test_db.py   # Offline টেস্ট (Telegram ছাড়াই)
```

## Installation (Ubuntu/VPS)
```bash
# 1. Python 3.11+ আছে কি না দেখুন
python3 --version

# 2. প্রজেক্টে যান ও venv বানান
cd telegram-file-sharing-bot
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# 3. .env বানান — BotFather থেকে নতুন টোকেন নিন
cp .env.example .env
nano .env   # BOT_TOKEN=... বসান

# 4. টেস্ট চালান (Telegram ছাড়াই DB যাচাই)
./venv/bin/python tests/test_db.py

# 5. বট চালান
./venv/bin/python main.py
```

## BotFather থেকে নতুন টোকেন
Telegram-এ @BotFather → `/newtoken` → আপনার বট বেছে নিন → নতুন টোকেন কপি করে
`.env`-এর `BOT_TOKEN=`-এ বসান। **পুরনো টোকেনটি বর্তমানে 401 Unauthorized দিচ্ছে
(revoke হয়ে গেছে), তাই নতুন টোকেন ছাড়া বট চলবে না।**

## চ্যানেল সেটআপ
1. বটকে চ্যানেলের Admin করুন (না করলে Force Join যাচাই কাজ করবে না)।
2. `/admin` → চ্যানেল যোগ/বাদ — সেখানেই সব নিয়ন্ত্রণ।

## ব্যবহার
- ব্যবহারকারী: `/start` → চ্যানেল জয়েন → ✅ Verify → Main Menu
  (Pᴀɴᴇʟ / Fʀᴇᴇ Pᴀɴᴇʟ / Oᴡɴᴇʀ Iᴅ)
- অ্যাডমিন (@TOPU_MODX): `/admin` → ফাইল আপলোড → প্রতিটি ফাইলের লিংক পাবেন,
  যেমন `https://t.me/TOPU_MODX_BOT?start=file_1`
- Collection: `/admin` → Collection তৈরি → এক লিংকে একাধিক ফাইল
- Backup: `/admin` → Database Backup — `bot.db` ফাইলটি অ্যাডমিনের Private Chat-এ আসবে

## 24/7 চালানো (systemd)
```bash
sudo cp topu-bot.service /etc/systemd/system/topu-bot.service
# (ফাইলটি এই প্রজেক্টেই আছে — WorkingDirectory আপনার পাথ অনুযায়ী মিলিয়ে নিন)
sudo systemctl daemon-reload
sudo systemctl enable --now topu-bot.service
sudo systemctl status topu-bot.service
```
VM/সার্ভার রিস্টার্ট হলেও বট নিজে চালু হবে; Auto Delete-এর বাকি কাজ
Database থেকে আবার তুলে নেওয়া হবে।

## নিরাপত্তা
- টোকেন শুধু `.env`-এ, কখনো কোডে নয়।
- Admin Panel শুধু `ADMIN_IDS` / `ADMIN_USERNAMES`-এর জন্য।
- ডুপ্লিকেট ফাইল (`file_unique_id`) আবার আপলোড হয় না।
- সব Error `bot.log` + `error_logs` টেবিলে সংরক্ষিত হয়।
