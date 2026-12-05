"""Offline tests — Telegram ছাড়াই Database + Settings + Auto Delete যাচাই করে।

চালানো:  ./venv/bin/python -m pytest tests/ -v
       অথবা: ./venv/bin/python tests/test_db.py
"""
import asyncio
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import Database  # noqa: E402


async def main():
    tmp = tempfile.mkdtemp()
    db = Database(os.path.join(tmp, "test.db"))
    await db.init()

    # 1. ডিফল্ট সেটিংস
    assert await db.get_setting("force_join") == "1", "Force Join ডিফল্ট ON হতে হবে"
    assert await db.get_setting("file_sharing") == "0", "File Sharing ডিফল্ট OFF হতে হবে"
    assert await db.get_setting("auto_delete") == "1", "Auto Delete ডিফল্ট ON হতে হবে"
    assert await db.get_setting("auto_delete_minutes") == "30"

    # 2. Force Join চ্যানেল seed + add/remove (মেইন + ব্যাকআপ — দুটোই seed হয়)
    chs = await db.list_channels()
    assert len(chs) == 2 and chs[0][1] == -1003484074696 and chs[1][1] == -1005688501961
    assert await db.add_channel(-100111222333, "Test", "", "https://t.me/test") is True
    assert await db.add_channel(-100111222333, "Test", "", "") is False  # ডুপ্লিকেট নয়
    await db.set_channel_enabled(chs[0][0], False)
    assert len(await db.list_channels(only_enabled=True)) == 2

    # 3. ফাইল: ডুপ্লিকেট file_unique_id আটকায়
    fid1, existed1 = await db.add_file(
        file_id="AAA", file_unique_id="UQ1", file_type="photo",
        file_name="a.jpg", uploaded_by=8459696648)
    fid2, existed2 = await db.add_file(
        file_id="AAA", file_unique_id="UQ1", file_type="photo",
        file_name="a.jpg", uploaded_by=8459696648)
    assert fid1 == fid2 and existed1 is False and existed2 is True
    f = await db.get_file(fid1)
    assert f and f["file_type"] == "photo"

    # 4. Collection: এক লিংকে একাধিক ফাইল
    fid3, _ = await db.add_file(file_id="BBB", file_unique_id="UQ2", file_type="video",
                                file_name="b.mp4", uploaded_by=8459696648)
    cid = await db.create_collection("Pack 1", "", 8459696648, [fid1, fid3])
    coll, files = await db.get_collection(cid)
    assert coll and len(files) == 2

    # 5. ডাউনলোড লগ + পরিসংখ্যান
    await db.log_download(111, "file", file_id=fid1)
    await db.log_download(222, "collection", collection_id=cid)
    s = await db.stats()
    assert s["total_files"] == 2 and s["total_collections"] == 1
    assert s["total_downloads"] == 2 and s["total_users"] == 0

    # 6. Auto Delete শিডিউল: Restart-এর পরও DB-তে থাকে
    await db.schedule_deletion(111, 999, int(time.time()) - 1)
    due = await db.due_deletions(int(time.time()))
    assert len(due) == 1 and due[0][2] == 999
    await db.remove_deletion(due[0][0])
    assert await db.due_deletions(int(time.time())) == []

    # 7. ব্যবহারকারী + Ban
    await db.upsert_user(111, "testuser", "Test")
    assert await db.is_banned(111) is False
    await db.set_banned(111, True)
    assert await db.is_banned(111) is True

    # 8. ফাইল ডিলিট করলে লিংক Expired হয় (get_file None দেয়)
    await db.delete_file(fid1)
    assert await db.get_file(fid1) is None

    print("✅ সব টেস্ট পাস হয়েছে (8/8)")


if __name__ == "__main__":
    asyncio.run(main())
