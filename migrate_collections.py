
# ============================================================
# 一次性資料遷移工具
# 將舊收藏（user_id = NULL）轉移給指定會員
# ============================================================

from contextlib import closing

from database import get_connection, make_title_key


# 要接收舊收藏的會員帳號
TARGET_USERNAME = "test_user_01"


def migrate_collections():

    with closing(get_connection()) as conn:

        # 1. 找出目標會員
        user = conn.execute(
            """
            SELECT id, username
            FROM users
            WHERE username_key = ?
            """,
            (TARGET_USERNAME.casefold(),)
        ).fetchone()

        if user is None:
            print("找不到指定會員，停止轉移。")
            return

        user_id = user["id"]

        # 2. 取得尚未分配會員的舊收藏
        old_rows = conn.execute(
            """
            SELECT id, title, category
            FROM collections
            WHERE user_id IS NULL
            ORDER BY id
            """
        ).fetchall()

        if not old_rows:
            print("沒有需要轉移的舊收藏。")
            return

        # 3. 取得這位會員目前已有的收藏
        owned_rows = conn.execute(
            """
            SELECT id, title, category
            FROM collections
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchall()

        # 記錄已有的名稱與分類
        seen = {}

        for row in owned_rows:
            key = (
                make_title_key(row["title"]),
                row["category"]
            )

            seen[key] = row["id"]

        # 4. 檢查舊收藏是否會造成重複
        conflicts = []

        for row in old_rows:

            key = (
                make_title_key(row["title"]),
                row["category"]
            )

            if key in seen:
                conflicts.append(
                    (
                        row["id"],
                        row["title"],
                        seen[key]
                    )
                )
            else:
                seen[key] = row["id"]

        # 5. 若有衝突，整批停止，不修改資料
        if conflicts:

            print("發現重複作品，尚未轉移任何收藏。")

            for old_id, title, existing_id in conflicts:
                print(
                    f"舊收藏 ID {old_id}：{title}，"
                    f"與 ID {existing_id} 重複"
                )

            return

        # 6. 確認後，使用交易更新資料
        with conn:

            for row in old_rows:
                conn.execute(
                    """
                    UPDATE collections
                    SET user_id = ?,
                        title_key = ?
                    WHERE id = ?
                      AND user_id IS NULL
                    """,
                    (
                        user_id,
                        make_title_key(row["title"]),
                        row["id"]
                    )
                )

        print(
            f"轉移完成！已將 {len(old_rows)} 筆收藏"
            f"指定給會員 {user['username']}。"
        )


if __name__ == "__main__":
    migrate_collections()
