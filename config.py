"""Configuration — সব সেটিংস Environment Variables থেকে আসে।
টোকেন কখনোই সোর্স কোডে লেখা যাবে না। .env ফাইল দেখুন (.env.example)।
"""
import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()

# httpx (aiogram-এর ভেতরে) এই VM-এর bracketed IPv6 NO_PROXY-এ ভাঙে,
# তাই এখানেই স্যানিটাইজ করা হলো। বাইরের সার্ভারে এর কোনো ক্ষতি নেই।
os.environ["NO_PROXY"] = "localhost,127.0.0.1"
os.environ["no_proxy"] = "localhost,127.0.0.1"


@dataclass
class Config:
    bot_token: str = os.getenv("BOT_TOKEN", "").strip()
    db_path: str = os.getenv("DB_PATH", "bot.db")
    owner_username: str = os.getenv("OWNER_USERNAME", "TOPU_MODX").lstrip("@")
    owner_id: int = int(os.getenv("OWNER_ID", "8459696648") or 8459696648)
    free_channel_link: str = os.getenv(
        "FREE_CHANNEL_LINK", "https://t.me/+yhaM9PDQgPliZWE1"
    )
    # Force Join-এর ডিফল্ট চ্যানেল (প্রথমবার DB খালি থাকলে seed হবে)
    default_channel_id: int = int(os.getenv("DEFAULT_CHANNEL_ID", "-1003484074696") or -1003484074696)
    default_channel_title: str = os.getenv("DEFAULT_CHANNEL_TITLE", "Main Channel")
    default_channel_link: str = os.getenv(
        "DEFAULT_CHANNEL_LINK", "https://t.me/+yhaM9PDQgPliZWE1"
    )
    # Force Join-এর ২য় (ব্যাকআপ) চ্যানেল — ডিফল্ট চ্যানেলের মতোই seed হবে
    backup_channel_id: int = int(os.getenv("BACKUP_CHANNEL_ID", "-1005688501961") or -1005688501961)
    backup_channel_title: str = os.getenv("BACKUP_CHANNEL_TITLE", "#1™ BACKUP CHANNEL")
    backup_channel_link: str = os.getenv(
        "BACKUP_CHANNEL_LINK", "https://t.me/TOPU_MODXXX"
    )
    admin_ids: set = field(default_factory=lambda: {
        int(x) for x in os.getenv("ADMIN_IDS", "8459696648").split(",") if x.strip().isdigit()
    })
    admin_usernames: set = field(default_factory=lambda: {
        u.strip().lstrip("@").lower()
        for u in os.getenv("ADMIN_USERNAMES", "TOPU_MODX").split(",") if u.strip()
    })

    def is_admin(self, user_id: int, username: str | None) -> bool:
        if user_id in self.admin_ids or user_id == self.owner_id:
            return True
        return bool(username and username.lower() in self.admin_usernames)


CONFIG = Config()
