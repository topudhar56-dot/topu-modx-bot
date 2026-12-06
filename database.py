"""SQLite Database (aiosqlite) — সব তথ্য এখানে, বট Restart হলেও হারাবে না।

Tables: users, admins, force_join_channels, files, collections,
collection_files, settings, download_logs, scheduled_deletions, error_logs
"""
import aiosqlite
import time
from config import CONFIG

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT, first_name TEXT,
    joined_at INTEGER NOT NULL, last_active INTEGER NOT NULL,
    is_banned INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS admins (
    user_id INTEGER PRIMARY KEY, username TEXT, added_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS force_join_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL DEFAULT '',
    username TEXT DEFAULT '',
    invite_link TEXT DEFAULT '',
    is_enabled INTEGER NOT NULL DEFAULT 1,
    added_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unique_code TEXT UNIQUE,
    file_id TEXT NOT NULL,
    file_unique_id TEXT NOT NULL UNIQUE,
    file_type TEXT NOT NULL,
    file_name TEXT DEFAULT '',
    caption TEXT DEFAULT '',
    description TEXT DEFAULT '',
    file_size INTEGER DEFAULT 0,
    mime_type TEXT DEFAULT '',
    uploaded_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    in_panel INTEGER NOT NULL DEFAULT 0,
    download_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unique_code TEXT UNIQUE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    download_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS collection_files (
    collection_id INTEGER NOT NULL,
    file_id INTEGER NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (collection_id, file_id),
    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
    FOREIGN KEY (file_id) REFERENCES files(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS download_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL, file_id INTEGER, collection_id INTEGER,
    kind TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS scheduled_deletions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL,
    delete_at INTEGER NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS error_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    where_ TEXT NOT NULL, error TEXT NOT NULL, created_at INTEGER NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "force_join": "1",        # 1 = ON, 0 = OFF
    "file_sharing": "0",      # ডিফল্ট OFF (মাস্টার প্রম্পট অনুযায়ী)
    "auto_delete": "1",       # ডিফল্ট ON
    "auto_delete_minutes": "30",
}


class Database:
    def __init__(self, path: str = CONFIG.db_path):
        self.path = path

    async def init(self):
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(SCHEMA)
            # পুরনো ডাটাবেসে files.in_panel কলাম যোগ (মাইগ্রেশন) — লিংকের
            # ফাইল আর প্রিমিয়াম প্যানেলের ফাইল আলাদা করার জন্য।
            cur = await db.execute("PRAGMA table_info(files)")
            cols = {r[1] for r in await cur.fetchall()}
            if "in_panel" not in cols:
                await db.execute(
                    "ALTER TABLE files ADD COLUMN in_panel INTEGER NOT NULL DEFAULT 0")
            for k, v in DEFAULT_SETTINGS.items():
                await db.execute(
                    "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (k, v)
                )
            # ডিফল্ট Force Join চ্যানেল + অ্যাডমিন seed — নাম/লিংক বদলালে
            # পুরনো DB-তেও নতুন নাম বসবে (ON CONFLICT আপডেট)।
            await db.execute(
                "INSERT INTO force_join_channels(chat_id, title, invite_link, added_at)"
                " VALUES(?, ?, ?, ?)"
                " ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title,"
                " invite_link=excluded.invite_link",
                (CONFIG.default_channel_id, CONFIG.default_channel_title,
                 CONFIG.default_channel_link, int(time.time())),
            )
            # ২য় (ব্যাকআপ) Force Join চ্যানেল seed — না থাকলে যোগ হবে।
            # Railway-এ ডাটাবেস মুছে গেলেও দুটো চ্যানেলই নিজে থেকে ফিরে আসবে,
            # অ্যাডমিন প্যানেল থেকে হাতে বসাতে হবে না।
            if CONFIG.backup_channel_id:
                await db.execute(
                    "INSERT INTO force_join_channels(chat_id, title, invite_link, added_at)"
                    " VALUES(?, ?, ?, ?)"
                    " ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title,"
                    " invite_link=excluded.invite_link",
                    (CONFIG.backup_channel_id, CONFIG.backup_channel_title,
                     CONFIG.backup_channel_link, int(time.time())),
                )
            await db.execute(
                "INSERT OR IGNORE INTO admins(user_id, username, added_at) VALUES(?, ?, ?)",
                (CONFIG.owner_id, CONFIG.owner_username, int(time.time())),
            )
            await db.commit()

    # ---------- settings ----------
    async def get_setting(self, key: str, default: str = "") -> str:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
            row = await cur.fetchone()
            return row[0] if row else default

    async def set_setting(self, key: str, value: str):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value)
            )
            await db.commit()

    async def get_all_settings(self) -> dict:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT key, value FROM settings")
            return {k: v for k, v in await cur.fetchall()}

    # ---------- users ----------
    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None):
        now = int(time.time())
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO users(user_id, username, first_name, joined_at, last_active)"
                " VALUES(?, ?, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET"
                " username=excluded.username, first_name=excluded.first_name,"
                " last_active=excluded.last_active",
                (user_id, username, first_name, now, now),
            )
            await db.commit()

    async def is_banned(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT is_banned FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            return bool(row and row[0])

    async def set_banned(self, user_id: int, banned: bool):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET is_banned=? WHERE user_id=?",
                             (1 if banned else 0, user_id))
            await db.commit()

    async def list_users(self, limit: int = 50):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT user_id, username, first_name, is_banned FROM users"
                " ORDER BY last_active DESC LIMIT ?", (limit,))
            return await cur.fetchall()

    # ---------- force join channels ----------
    async def add_channel(self, chat_id: int, title: str, username: str, invite_link: str) -> bool:
        try:
            async with aiosqlite.connect(self.path) as db:
                await db.execute(
                    "INSERT INTO force_join_channels(chat_id, title, username, invite_link, added_at)"
                    " VALUES(?, ?, ?, ?, ?)",
                    (chat_id, title, username, invite_link, int(time.time())),
                )
                await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

    async def remove_channel(self, channel_id: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM force_join_channels WHERE id=?", (channel_id,))
            await db.commit()

    async def set_channel_enabled(self, channel_id: int, enabled: bool):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE force_join_channels SET is_enabled=? WHERE id=?",
                             (1 if enabled else 0, channel_id))
            await db.commit()

    async def list_channels(self, only_enabled: bool = False):
        q = "SELECT id, chat_id, title, username, invite_link, is_enabled FROM force_join_channels"
        if only_enabled:
            q += " WHERE is_enabled=1"
        q += " ORDER BY id"
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(q)
            return await cur.fetchall()

    # ---------- files ----------
    async def add_file(self, *, file_id: str, file_unique_id: str, file_type: str,
                       file_name: str = "", caption: str = "", description: str = "",
                       file_size: int = 0, mime_type: str = "", uploaded_by: int):
        """ডুপ্লিকেট file_unique_id থাকলে আগের ফাইলটিই ফেরত দেয় (পুনরায় আপলোড রোধ)।

        তবে আগের ফাইলটি ডিলিট করা (is_active=0) থাকলে আবার চালু করে দেয়।
        আগে এখানেই বাগ ছিল: ডিলিট করা ফাইল আবার আপলোড করলে "♻️ আগেই ছিল"
        বলে পুরনো (ডিলিট করা) লিংকই ফেরত যেত, আর সেই লিংকে ক্লিক করলে
        get_file() (is_active=1 ছাঁকনি) ফাইলটি খুঁজে পেত না — "মুছে ফেলা হয়েছে" দেখাত।
        """
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT id, is_active FROM files WHERE file_unique_id=?", (file_unique_id,))
            row = await cur.fetchone()
            if row:
                if row[1]:
                    return row[0], True
                # ডিলিট করা ফাইল আবার আপলোড — চালু করে নতুন তথ্য বসাও
                await db.execute(
                    "UPDATE files SET file_id=?, file_type=?, file_name=?, caption=?,"
                    " description=?, file_size=?, mime_type=?, uploaded_by=?,"
                    " created_at=?, is_active=1 WHERE id=?",
                    (file_id, file_type, file_name, caption, description,
                     file_size, mime_type, uploaded_by, int(time.time()), row[0]),
                )
                await db.commit()
                return row[0], False
            cur = await db.execute(
                "INSERT INTO files(file_id, file_unique_id, file_type, file_name, caption,"
                " description, file_size, mime_type, uploaded_by, created_at)"
                " VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (file_id, file_unique_id, file_type, file_name, caption, description,
                 file_size, mime_type, uploaded_by, int(time.time())),
            )
            fid = cur.lastrowid
            await db.execute("UPDATE files SET unique_code=? WHERE id=?", (f"file_{fid}", fid))
            await db.commit()
            return fid, False

    async def get_file(self, file_id: int):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM files WHERE id=? AND is_active=1", (file_id,))
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_files(self, limit: int = 100):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM files WHERE is_active=1 ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in await cur.fetchall()]

    async def list_panel_files(self, limit: int = 100):
        """শুধু প্রিমিয়াম প্যানেলে (⭐) থাকা ফাইল — #1 PANEL বাটনে এগুলোই দেখাবে।
        লিংকের জন্য আপলোড করা ফাইল (in_panel=0) এখানে আসবে না।"""
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM files WHERE is_active=1 AND in_panel=1"
                " ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in await cur.fetchall()]

    async def set_file_in_panel(self, file_id: int, in_panel: bool):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE files SET in_panel=? WHERE id=?",
                             (1 if in_panel else 0, file_id))
            await db.commit()

    async def delete_file(self, file_id: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE files SET is_active=0 WHERE id=?", (file_id,))
            await db.commit()

    # ---------- collections ----------
    async def create_collection(self, title: str, description: str, created_by: int, file_ids: list[int]) -> int:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "INSERT INTO collections(title, description, created_by, created_at)"
                " VALUES(?, ?, ?, ?)", (title, description, created_by, int(time.time())))
            cid = cur.lastrowid
            await db.execute("UPDATE collections SET unique_code=? WHERE id=?", (f"collection_{cid}", cid))
            for pos, fid in enumerate(file_ids):
                await db.execute(
                    "INSERT OR IGNORE INTO collection_files(collection_id, file_id, position)"
                    " VALUES(?, ?, ?)", (cid, fid, pos))
            await db.commit()
            return cid

    async def get_collection(self, collection_id: int):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM collections WHERE id=? AND is_active=1", (collection_id,))
            row = await cur.fetchone()
            if not row:
                return None, []
            cur = await db.execute(
                "SELECT f.* FROM files f JOIN collection_files cf ON cf.file_id=f.id"
                " WHERE cf.collection_id=? AND f.is_active=1 ORDER BY cf.position",
                (collection_id,))
            return dict(row), [dict(r) for r in await cur.fetchall()]

    async def list_collections(self, limit: int = 50):
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM collections WHERE is_active=1 ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in await cur.fetchall()]

    async def delete_collection(self, collection_id: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE collections SET is_active=0 WHERE id=?", (collection_id,))
            await db.commit()

    # ---------- logs / stats ----------
    async def log_download(self, user_id: int, kind: str, file_id: int | None = None,
                           collection_id: int | None = None):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO download_logs(user_id, file_id, collection_id, kind, created_at)"
                " VALUES(?, ?, ?, ?, ?)", (user_id, file_id, collection_id, kind, int(time.time())))
            if kind == "file" and file_id:
                await db.execute("UPDATE files SET download_count=download_count+1 WHERE id=?", (file_id,))
            if kind == "collection" and collection_id:
                await db.execute(
                    "UPDATE collections SET download_count=download_count+1 WHERE id=?", (collection_id,))
            await db.commit()

    async def stats(self) -> dict:
        async with aiosqlite.connect(self.path) as db:
            async def one(q, args=()):
                cur = await db.execute(q, args)
                return (await cur.fetchone())[0]
            day_ago = int(time.time()) - 86400
            return {
                "total_users": await one("SELECT COUNT(*) FROM users"),
                "active_users_24h": await one(
                    "SELECT COUNT(*) FROM users WHERE last_active>=?", (day_ago,)),
                "total_files": await one("SELECT COUNT(*) FROM files WHERE is_active=1"),
                "total_collections": await one("SELECT COUNT(*) FROM collections WHERE is_active=1"),
                "total_downloads": await one("SELECT COUNT(*) FROM download_logs"),
                "total_link_clicks": await one(
                    "SELECT COUNT(*) FROM download_logs WHERE kind IN ('file','collection')"),
                "total_channels": await one(
                    "SELECT COUNT(*) FROM force_join_channels WHERE is_enabled=1"),
                "banned_users": await one("SELECT COUNT(*) FROM users WHERE is_banned=1"),
            }

    # ---------- scheduled deletions (persistent) ----------
    async def schedule_deletion(self, chat_id: int, message_id: int, delete_at: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO scheduled_deletions(chat_id, message_id, delete_at, created_at)"
                " VALUES(?, ?, ?, ?)", (chat_id, message_id, delete_at, int(time.time())))
            await db.commit()

    async def due_deletions(self, now: int):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT id, chat_id, message_id FROM scheduled_deletions WHERE delete_at<=?", (now,))
            return await cur.fetchall()

    async def remove_deletion(self, deletion_id: int):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM scheduled_deletions WHERE id=?", (deletion_id,))
            await db.commit()

    async def log_error(self, where: str, error: str):
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO error_logs(where_, error, created_at) VALUES(?, ?, ?)",
                (where, error[:2000], int(time.time())))
            await db.commit()


DB = Database()
