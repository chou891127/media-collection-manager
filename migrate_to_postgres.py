
# ============================================================
# Lesson 33 Part 4
# SQLite -> Neon PostgreSQL 資料遷移
#
# 目標：
# 1. 保留原本會員 ID 與密碼雜湊
# 2. 保留收藏 ID 與 user_id
# 3. 驗證轉移前後的資料
# 4. 發生錯誤時取消 PostgreSQL 的所有寫入
# ============================================================

import os
from contextlib import closing

import psycopg
from dotenv import load_dotenv

from database import get_connection


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("找不到 DATABASE_URL，請檢查 .env")


def migrate():

    # 1. 從原本 SQLite 讀出資料
    with closing(get_connection()) as sqlite_conn:

        users = [
            tuple(row)
            for row in sqlite_conn.execute(
                """
                SELECT id, username, username_key, password_hash
                FROM users
                ORDER BY id
                """
            ).fetchall()
        ]

        collections = [
            tuple(row)
            for row in sqlite_conn.execute(
                """
                SELECT
                    id, title, title_key,
                    category, rating, user_id
                FROM collections
                ORDER BY id
                """
            ).fetchall()
        ]

        # 檢查 SQLite 是否有外鍵錯誤
        fk_errors = sqlite_conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if fk_errors:
            raise RuntimeError("SQLite 存在外鍵錯誤，停止遷移")

    print(f"SQLite 會員：{len(users)} 筆")
    print(f"SQLite 收藏：{len(collections)} 筆")

    # 2. 連接 Neon
    # with 會管理交易：
    # 正常結束 -> COMMIT
    # 發生例外 -> ROLLBACK
    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=15
    ) as pg_conn:

        # 3. 確保 Neon 尚未有資料
        pg_users = pg_conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        pg_collections = pg_conn.execute(
            "SELECT COUNT(*) FROM collections"
        ).fetchone()[0]

        if pg_users != 0 or pg_collections != 0:
            raise RuntimeError(
                "Neon 資料表不是空的，停止遷移，避免重複資料"
            )

        # 4. 先轉移會員
        # 保留原本的密碼雜湊，不需要重新設定密碼
        for user in users:
            pg_conn.execute(
                """
                INSERT INTO users (
                    id, username, username_key, password_hash
                )
                VALUES (%s, %s, %s, %s)
                """,
                user
            )

        # 5. 再轉移收藏
        # 因為 collections.user_id 參照 users.id
        for collection in collections:
            pg_conn.execute(
                """
                INSERT INTO collections (
                    id, title, title_key,
                    category, rating, user_id
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                collection
            )

        # 6. 修正自動增加 ID 的序列
        # 避免未來新增會員或收藏時 ID 衝突
        pg_conn.execute(
            """
            SELECT setval(
                pg_get_serial_sequence('public.users', 'id'),
                COALESCE((SELECT MAX(id) FROM users), 1),
                EXISTS(SELECT 1 FROM users)
            )
            """
        )

        pg_conn.execute(
            """
            SELECT setval(
                pg_get_serial_sequence('public.collections', 'id'),
                COALESCE((SELECT MAX(id) FROM collections), 1),
                EXISTS(SELECT 1 FROM collections)
            )
            """
        )

        # 7. 重新讀取 Neon 資料，逐筆比對
        migrated_users = pg_conn.execute(
            """
            SELECT id, username, username_key, password_hash
            FROM users
            ORDER BY id
            """
        ).fetchall()

        migrated_collections = pg_conn.execute(
            """
            SELECT
                id, title, title_key,
                category, rating, user_id
            FROM collections
            ORDER BY id
            """
        ).fetchall()

        if migrated_users != users:
            raise RuntimeError("會員資料比對失敗，取消遷移")

        if migrated_collections != collections:
            raise RuntimeError("收藏資料比對失敗，取消遷移")

        print("會員資料比對成功！")
        print("收藏資料比對成功！")

    # 8. 離開 with 後交易已提交
    print("✅ SQLite -> Neon 資料遷移完成！")


if __name__ == "__main__":
    migrate()
