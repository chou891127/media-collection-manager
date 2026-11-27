
# ============================================================
# Media Collection Manager
# FastAPI + PostgreSQL + JWT 會員收藏管理系統
# ============================================================


# ============================================================
# 1. 匯入套件
# ============================================================

import os
#import sqlite3
import jwt
from psycopg.errors import UniqueViolation

from pathlib import Path
from contextlib import asynccontextmanager #, closing
from datetime import datetime, timedelta, timezone
from typing import Literal, Annotated

from dotenv import load_dotenv
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Depends
)

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pydantic import (
    BaseModel,
    Field,
    field_validator
)

# 從 database.py 匯入資料庫工具
from database_postgres import (
    get_connection,
    init_db,
    row_to_dict,
    make_title_key
)

import csv
import io

from fastapi.responses import StreamingResponse


# ============================================================
# 2. JWT 設定
# ============================================================

# 取得 main.py 所在的專案資料夾
BASE_DIR = Path(__file__).resolve().parent

# 明確指定 .env 位置，避免從其他資料夾啟動時找不到
load_dotenv(BASE_DIR / ".env")

# 從 .env 讀取 JWT 密鑰
SECRET_KEY = os.getenv("JWT_SECRET_KEY")

# 密鑰不存在或太短，就阻止系統啟動
if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError(
        "請在 .env 設定至少 32 字元的 JWT_SECRET_KEY"
    )

# JWT 簽署演算法
ALGORITHM = "HS256"

# Token 有效期限：30 分鐘
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# 讀取 HTTP Authorization Header 中的 Bearer Token
bearer_scheme = HTTPBearer(auto_error=False)

# 建立 Argon2 密碼雜湊工具
password_hasher = PasswordHash.recommended()


# ============================================================
# 3. FastAPI 啟動設定
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    # 伺服器啟動時檢查 Neon PostgreSQL 資料表
    # 會檢查 users 和 collections 資料表
    init_db()

    yield

    # 伺服器關閉時，目前沒有額外清理工作


app = FastAPI(
    title="Media Collection Manager",
    description="動漫、電影、遊戲收藏管理系統",
    version="1.0.0",
    lifespan=lifespan
)


# ============================================================
# 4. 前端網頁設定
# ============================================================

# 前端資料夾位置
FRONTEND_DIR = BASE_DIR / "frontend"

# 提供 CSS 和 JavaScript 檔案
app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


# 網站入口
@app.get("/app")
def frontend_home():

    return FileResponse(
        FRONTEND_DIR / "index.html"
    )


# ============================================================
# 5. Pydantic 資料模型
# ============================================================

# 新增或修改收藏時使用的資料格式
class CollectionCreate(BaseModel):

    # 作品名稱
    title: str = Field(min_length=1)

    # 只允許三種分類
    category: Literal["anime", "movie", "game"]

    # 評分只能是 1～10 的整數
    rating: int = Field(ge=1, le=10)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str):

        # 移除作品名稱前後空白
        value = value.strip()

        # 不允許只輸入空白
        if not value:
            raise ValueError("作品名稱不能只有空白")

        return value


# 會員註冊資料格式
class UserRegister(BaseModel):

    username: str = Field(min_length=2, max_length=30)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str):

        # 去除帳號前後空白
        value = value.strip()

        # 檢查實際長度
        if not 2 <= len(value) <= 30:
            raise ValueError("帳號長度必須為 2～30 字元")

        # 帳號不能含有空白
        if any(char.isspace() for char in value):
            raise ValueError("帳號不能包含空白")

        return value


# 會員登入資料格式
class UserLogin(BaseModel):

    username: str
    password: str


# 登入成功後回傳的資料格式
class TokenResponse(BaseModel):

    access_token: str
    token_type: str


# ============================================================
# 6. 密碼工具
# ============================================================

def hash_password(password: str):

    # 將原始密碼轉成 Argon2 雜湊
    return password_hasher.hash(password)


def verify_password(
    password: str,
    hashed_password: str
):

    # 驗證輸入的密碼是否正確
    return password_hasher.verify(
        password,
        hashed_password
    )


# ============================================================
# 7. JWT 工具
# ============================================================

def create_access_token(user_id: int):

    # 取得目前的 UTC 時間
    now = datetime.now(timezone.utc)

    # 計算過期時間
    expire = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    # JWT Payload
    payload = {
        "sub": str(user_id),  # 會員 ID
        "iat": now,           # 發行時間
        "exp": expire         # 到期時間
    }

    # 使用 SECRET_KEY 簽署 JWT
    token = jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


# ============================================================
# 8. 驗證目前登入會員
# ============================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
):

    # 沒有提供 JWT
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="尚未登入",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 確認使用 Bearer 驗證方式
    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="驗證方式錯誤",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = credentials.credentials

    try:
        # 驗證 JWT 簽章、有效期限與必要欄位
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={
                "require": ["sub", "iat", "exp"]
            }
        )

        # 取得 JWT 中的會員 ID
        user_id_text = payload["sub"]

        # 僅允許正整數格式的會員 ID
        if (
            not isinstance(user_id_text, str)
            or not user_id_text.isdecimal()
        ):
            raise ValueError("Invalid user ID")

        user_id = int(user_id_text)

        if user_id <= 0:
            raise ValueError("Invalid user ID")

    except (InvalidTokenError, ValueError, TypeError):

        raise HTTPException(
            status_code=401,
            detail="Token 無效或已過期",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 從資料庫確認會員仍然存在
    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT id, username
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=401,
            detail="會員不存在",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 回傳已驗證的會員資料
    return row_to_dict(row)


# ============================================================
# 9. 基本 API
# ============================================================


# ============================================================
# 網站首頁：直接顯示前端登入 / 收藏管理介面
# ============================================================

@app.get("/")
def home():

    # 回傳 frontend/index.html
    return FileResponse(
        FRONTEND_DIR / "index.html"
    )



# ============================================================
# 10. 會員註冊
# POST /users/register
# ============================================================


@app.post("/users/register", status_code=201)
def register_user(user: UserRegister):

    username_key = user.username.casefold()

    # 密碼經過 Argon2 雜湊處理
    hashed_password = hash_password(user.password)

    try:

        # PostgreSQL 連線自動管理交易
        with get_connection() as conn:

            row = conn.execute(
                """
                INSERT INTO users (
                    username,
                    username_key,
                    password_hash
                )
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (
                    user.username,
                    username_key,
                    hashed_password
                )
            ).fetchone()

            new_id = row["id"]

    except UniqueViolation as error:

        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        ) from error

    return {
        "id": new_id,
        "username": user.username,
        "message": "User registered successfully"
    }



# ============================================================
# 11. 會員登入
# POST /users/login
# ============================================================

@app.post(
    "/users/login",
    response_model=TokenResponse
)
def login_user(user: UserLogin):

    username_key = user.username.strip().casefold()

    # 根據 username_key 尋找會員
    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT id, username, password_hash
            FROM users
            WHERE username_key = %s
            """,
            (username_key,)
        ).fetchone()

    # 帳號不存在
    if row is None:
        raise HTTPException(
            status_code=401,
            detail="找不到此帳號"
        )

    # 密碼錯誤
    if not verify_password(
        user.password,
        row["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="密碼錯誤，請重新輸入"
        )

    # 登入成功，建立 JWT
    access_token = create_access_token(
        user_id=row["id"]
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# ============================================================
# 12. 查詢目前登入的會員
# GET /users/me
# ============================================================

@app.get("/users/me")
def read_current_user(
    current_user: dict = Depends(get_current_user)
):

    return {
        "id": current_user["id"],
        "username": current_user["username"]
    }


# ============================================================
# 13. 查詢個人收藏（搜尋 / 篩選 / 排序）
# GET /collections
# ============================================================

@app.get("/collections")
def get_collections(

    # 作品名稱搜尋
    title: str | None = None,

    # 可同時選擇多個分類
    category: list[
        Literal["anime", "movie", "game"]
    ] | None = Query(default=None),

    # 可同時選擇多個評分
    rating: list[
        Annotated[int, Field(ge=1, le=10)]
    ] | None = Query(default=None),

    # 排序欄位
    sort_by: Literal[
        "id", "rating", "category"
    ] = "id",

    # 排序方向
    order: Literal["asc", "desc"] = "asc",

    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),

    # 必須登入才能查詢
    current_user: dict = Depends(get_current_user)
    
):

    # 只查目前登入會員的收藏
    sql = """
        SELECT id, title, category, rating
        FROM collections
        WHERE user_id = %s
    """

    params = [current_user["id"]]

    # 名稱搜尋：忽略大小寫及空白
    if title is not None:

        sql += " AND strpos(title_key, %s) > 0"
        params.append(make_title_key(title))

    # 分類多選
    if category:

        placeholders = ", ".join(
            ["%s"] * len(category)
        )

        sql += f" AND category IN ({placeholders})"
        params.extend(category)

    # 評分多選
    if rating:

        placeholders = ", ".join(
            ["%s"] * len(rating)
        )

        sql += f" AND rating IN ({placeholders})"
        params.extend(rating)

    # 動態排序
    # sort_by / order 已由 Literal 限制允許值
    sql += (
        f" ORDER BY {sort_by} "
        f"{order.upper()}, id ASC"
    )

   
    # ============================================================
    # Lesson 32：收藏分頁功能
    # ============================================================

    # 計算要跳過前面幾筆收藏
    offset = (page - 1) * page_size

    # 多查詢一筆，讓前端判斷是否還有下一頁
    limit = page_size + 1

    # 在原本 SQL 後面加上 LIMIT 和 OFFSET
    # 注意：原本的 sql 必須已經包含 ORDER BY
    sql += " LIMIT %s OFFSET %s"

    # 將分頁參數加入原本的 SQL 參數
    params.extend([limit, offset])

    # 查詢 Neon PostgreSQL
    with get_connection() as conn:

        rows = conn.execute(
            sql,
            params
        ).fetchall()

    # 保留原本 API 回傳格式
    return [
        row_to_dict(row)
        for row in rows
    ]




# ============================================================
# Lesson 31：匯出目前會員的收藏清單
# ============================================================

@app.get("/collections/export/csv")
def export_collections_csv(
    current_user: dict = Depends(get_current_user)
):

    # 只查詢目前登入會員的收藏
    with get_connection() as conn:

        rows = conn.execute(
            """
            SELECT id, title, category, rating
            FROM collections
            WHERE user_id = %s
            ORDER BY id ASC
            """,
            (current_user["id"],)
        ).fetchall()

    # 建立記憶體中的 CSV 文字檔
    output = io.StringIO()

    writer = csv.writer(output)

    # CSV 第一列：欄位名稱
    writer.writerow([
        "ID",
        "作品名稱",
        "分類",
        "評分"
    ])

    # 將每筆收藏寫入 CSV
    for row in rows:
        writer.writerow([
            row["id"],
            row["title"],
            row["category"],
            row["rating"]
        ])

    # 使用 UTF-8 BOM，讓 Excel 更容易正確辨識中文
    csv_content = "\ufeff" + output.getvalue()

    # 回傳可下載的 CSV 檔案
    return StreamingResponse(
        iter([csv_content.encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                'attachment; filename="my_collections.csv"'
        }
    )




# ============================================================
# 14. 統計目前會員的全部收藏
# GET /collections/count
# ============================================================

@app.get("/collections/count")
def get_collection_count(
    current_user: dict = Depends(get_current_user)
):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM collections
            WHERE user_id = %s
            """,
            (current_user["id"],)
        ).fetchone()

    return {
        "total": row["total"]
    }


# ============================================================
# 15. 統計目前會員的指定分類
# GET /collections/anime/count
# GET /collections/movie/count
# GET /collections/game/count
# ============================================================

@app.get("/collections/{category}/count")
def get_category_count(

    category: Literal["anime", "movie", "game"],

    current_user: dict = Depends(get_current_user)
):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM collections
            WHERE user_id = %s
              AND category = %s
            """,
            (
                current_user["id"],
                category
            )
        ).fetchone()

    return {
        "category": category,
        "total": row["total"]
    }


# ============================================================
# 16. 查詢單筆個人收藏
# GET /collections/{id}
# ============================================================

@app.get("/collections/{id}")
def get_collection(

    id: int,

    current_user: dict = Depends(get_current_user)
):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT id, title, category, rating
            FROM collections
            WHERE id = %s
              AND user_id = %s
            """,
            (
                id,
                current_user["id"]
            )
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Collection not found"
        )

    return row_to_dict(row)


# ============================================================
# 17. 新增個人收藏
# POST /collections
# ============================================================


@app.post("/collections", status_code=201)
def add_collection(
    collection: CollectionCreate,
    current_user: dict = Depends(get_current_user)
):

    title_key = make_title_key(collection.title)

    try:

        with get_connection() as conn:

            # 新增收藏並直接回傳新增的資料
            row = conn.execute(
                """
                INSERT INTO collections (
                    title,
                    title_key,
                    category,
                    rating,
                    user_id
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, title, category, rating
                """,
                (
                    collection.title,
                    title_key,
                    collection.category,
                    collection.rating,
                    current_user["id"]
                )
            ).fetchone()

    except UniqueViolation as error:

        raise HTTPException(
            status_code=409,
            detail="Collection already exists"
        ) from error

    return row_to_dict(row)


# ============================================================
# 18. 修改個人收藏
# PUT /collections/{id}
# ============================================================


@app.put("/collections/{id}")
def update_collection(
    id: int,
    updated: CollectionCreate,
    current_user: dict = Depends(get_current_user)
):

    title_key = make_title_key(updated.title)

    try:

        with get_connection() as conn:

            row = conn.execute(
                """
                UPDATE collections
                SET title = %s,
                    title_key = %s,
                    category = %s,
                    rating = %s
                WHERE id = %s
                  AND user_id = %s
                RETURNING id, title, category, rating
                """,
                (
                    updated.title,
                    title_key,
                    updated.category,
                    updated.rating,
                    id,
                    current_user["id"]
                )
            ).fetchone()

    except UniqueViolation as error:

        raise HTTPException(
            status_code=409,
            detail="Collection already exists"
        ) from error

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Collection not found"
        )

    return row_to_dict(row)



# ============================================================
# 19. 刪除個人收藏
# DELETE /collections/{id}
# ============================================================


@app.delete("/collections/{id}")
def delete_collection(
    id: int,
    current_user: dict = Depends(get_current_user)
):

    with get_connection() as conn:

        row = conn.execute(
            """
            DELETE FROM collections
            WHERE id = %s
              AND user_id = %s
            RETURNING id
            """,
            (
                id,
                current_user["id"]
            )
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Collection not found"
        )

    return {
        "message": "Collection deleted successfully",
        "deleted_id": row["id"]
    }

