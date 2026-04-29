"""SQLite 資料庫模組

封裝 SQLite 連線管理與對話紀錄 CRUD 操作。
使用 aiosqlite 實現 async 存取，避免阻塞事件迴圈。
啟用 WAL 模式提升併發讀寫效能。
"""

import logging
from datetime import datetime, timedelta
from pathlib import Path

import aiosqlite

from app.config import get_settings

logger = logging.getLogger(__name__)

# 模組層級的資料庫路徑（由 init_db 設定）
_db_path: str = ""


def _get_db_path() -> str:
    """取得資料庫檔案路徑"""
    global _db_path
    if not _db_path:
        settings = get_settings()
        _db_path = settings.database_path
    return _db_path


async def _get_connection() -> aiosqlite.Connection:
    """取得資料庫連線"""
    db = await aiosqlite.connect(_get_db_path())
    db.row_factory = aiosqlite.Row
    return db


async def init_db() -> None:
    """初始化資料庫：建立資料表與索引

    應在應用啟動時呼叫。
    """
    db_path = _get_db_path()

    # 確保資料庫目錄存在
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        # 啟用 WAL 模式
        await db.execute("PRAGMA journal_mode=WAL")

        # 建立對話紀錄資料表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id         INTEGER   PRIMARY KEY AUTOINCREMENT,
                user_id    TEXT      NOT NULL,
                role       TEXT      NOT NULL CHECK (role IN ('user', 'model')),
                content    TEXT      NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 建立索引：加速按使用者查詢
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_user_id
                ON conversations (user_id)
        """)

        # 建立索引：加速過期資料清理
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_created_at
                ON conversations (created_at)
        """)

        await db.commit()

    logger.info("資料庫初始化完成：%s", db_path)


async def save_message(user_id: str, role: str, content: str) -> None:
    """儲存單則對話紀錄

    Args:
        user_id: LINE 使用者 ID
        role: 訊息角色，'user' 或 'model'
        content: 訊息內容
    """
    async with aiosqlite.connect(_get_db_path()) as db:
        await db.execute(
            """
            INSERT INTO conversations (user_id, role, content)
            VALUES (?, ?, ?)
            """,
            (user_id, role, content),
        )
        await db.commit()

    logger.debug("已儲存對話：user_id=%s, role=%s", user_id, role)


async def get_history(user_id: str, limit: int = 10) -> list[dict]:
    """取得最近 N 輪對話（依時間正序回傳，便於組裝 Gemini prompt）

    Args:
        user_id: LINE 使用者 ID
        limit: 取得的對話筆數上限（預設 10）

    Returns:
        對話紀錄列表，每筆包含 role、content、created_at
    """
    async with aiosqlite.connect(_get_db_path()) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT role, content, created_at
            FROM conversations
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        rows = await cursor.fetchall()

    # 反轉為正序（由舊到新）
    return [dict(row) for row in reversed(rows)]


async def delete_history(user_id: str) -> int:
    """清除指定使用者的所有對話紀錄

    Args:
        user_id: LINE 使用者 ID

    Returns:
        被刪除的紀錄筆數
    """
    async with aiosqlite.connect(_get_db_path()) as db:
        cursor = await db.execute(
            "DELETE FROM conversations WHERE user_id = ?",
            (user_id,),
        )
        deleted_count = cursor.rowcount
        await db.commit()

    logger.info("已清除對話紀錄：user_id=%s, 筆數=%d", user_id, deleted_count)
    return deleted_count


async def cleanup_expired(days: int = 30) -> int:
    """清理超過指定天數的歷史對話紀錄

    Args:
        days: 保留天數（預設 30 天）

    Returns:
        被清理的紀錄筆數
    """
    cutoff = datetime.now() - timedelta(days=days)

    async with aiosqlite.connect(_get_db_path()) as db:
        cursor = await db.execute(
            "DELETE FROM conversations WHERE created_at < ?",
            (cutoff.isoformat(),),
        )
        cleaned_count = cursor.rowcount
        await db.commit()

    if cleaned_count > 0:
        logger.info("已清理過期對話紀錄：%d 筆（超過 %d 天）", cleaned_count, days)

    return cleaned_count
