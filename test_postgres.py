import os
import psycopg
from dotenv import load_dotenv

# 載入 .env
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("找不到 DATABASE_URL，請檢查 .env")

# 測試 Neon PostgreSQL 連線
with psycopg.connect(
    DATABASE_URL,
    connect_timeout=15
) as conn:

    with conn.cursor() as cursor:

        cursor.execute("SELECT current_database()")

        database_name = cursor.fetchone()[0]

        print("✅ PostgreSQL 連線成功！")
        print("目前資料庫：", database_name)