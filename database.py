
import sqlite3
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).resolve().parent / "media.db"


def make_title_key(title: str):
    return "".join(title.split()).casefold()


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    # SQLite 每次連線都需要啟用外鍵檢查
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db():

    with closing(get_connection()) as conn:
        with conn:

            # 1. 會員資料表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    username_key TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL
                )
            """)

            # 2. 收藏資料表
            conn.execute("""
                CREATE TABLE IF NOT EXISTS collections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    title_key TEXT,
                    category TEXT NOT NULL
                        CHECK (category IN ('anime', 'movie', 'game')),
                    rating INTEGER NOT NULL
                        CHECK (rating BETWEEN 1 AND 10),
                    user_id INTEGER
                        REFERENCES users(id)
                )
            """)

            # 3. 檢查舊資料表有哪些欄位
            columns = conn.execute(
                "PRAGMA table_info(collections)"
            ).fetchall()

            column_names = [
                column["name"] for column in columns
            ]

            # 4. 相容沒有 title_key 的舊資料庫
            if "title_key" not in column_names:
                conn.execute("""
                    ALTER TABLE collections
                    ADD COLUMN title_key TEXT
                """)

            # 5. 相容沒有 user_id 的舊資料庫
            if "user_id" not in column_names:
                conn.execute("""
                    ALTER TABLE collections
                    ADD COLUMN user_id INTEGER
                    REFERENCES users(id)
                """)

            # 6. 讀取現有收藏
            rows = conn.execute("""
                SELECT id, title, category, user_id
                FROM collections
            """).fetchall()

            seen = {}

            for row in rows:
                key = make_title_key(row["title"])
                owner = row["user_id"]

                # 保護已經有會員歸屬的資料
                if owner is not None:
                    pair = (owner, key, row["category"])

                    if pair in seen:
                        raise RuntimeError(
                            f"同一會員有重複收藏："
                            f"ID {seen[pair]} 和 ID {row['id']}"
                        )

                    seen[pair] = row["id"]

            # 7. 更新所有作品的 title_key
            for row in rows:
                conn.execute("""
                    UPDATE collections
                    SET title_key = ?
                    WHERE id = ?
                """, (
                    make_title_key(row["title"]),
                    row["id"]
                ))

            # 8. 移除舊的全站防重複索引
            conn.execute("""
                DROP INDEX IF EXISTS
                idx_collections_title_key_category
            """)

            conn.execute("""
                DROP INDEX IF EXISTS
                idx_collections_unique_title_category
            """)

            # 9. 建立會員專屬防重複索引
            conn.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_collections_user_title_category
                ON collections (
                    user_id,
                    title_key,
                    category
                )
            """)


def row_to_dict(row):

    if row is None:
        return None

    return dict(row)
