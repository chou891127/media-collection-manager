
# ============================================================
# Lesson 33 Part 5
# Neon PostgreSQL 資料庫連線
# ============================================================

import os

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv


# 讀取 .env
load_dotenv()


# 取得 Neon 連線網址
DATABASE_URL = os.getenv("DATABASE_URL")


def make_title_key(title: str) -> str:
    """
    統一作品名稱：
    1. 移除所有空白
    2. 忽略英文字母大小寫

    GTA 6、gta6、GTA6 會得到相同的 key
    """
    return "".join(title.split()).casefold()


def get_connection():
    """
    建立 PostgreSQL 連線。

    dict_row 讓查詢結果可以像字典一樣使用：
    row["id"]
    row["username"]
    """

    if not DATABASE_URL:
        raise RuntimeError(
            "找不到 DATABASE_URL，請檢查 .env"
        )

    conn = psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=15
    )

    return conn


def row_to_dict(row):
    """
    將資料庫查詢結果轉成一般字典。
    """

    return dict(row) if row is not None else None


def init_db():
    """
    檢查 Neon 是否已建立需要的資料表。

    這裡先不自動修改資料表結構，
    避免誤動已經完成資料遷移的資料庫。
    """

    with get_connection() as conn:

        rows = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN ('users', 'collections')
            """
        ).fetchall()

        table_names = {
            row["table_name"]
            for row in rows
        }

        required_tables = {"users", "collections"}

        missing = required_tables - table_names

        if missing:
            raise RuntimeError(
                f"Neon 缺少資料表：{sorted(missing)}"
            )
