"""FastAPI 應用程式入口

LINE Bot 智慧股票聊天助手的主程式入口。
負責初始化 FastAPI app、註冊路由、啟動時初始化資料庫。
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import database
from app.config import get_settings
from app.webhook import webhook_router

# 設定日誌
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """應用程式生命週期管理

    啟動時：初始化資料庫、清理過期紀錄
    關閉時：清理資源
    """
    # 啟動
    logger.info("🚀 LINE Bot 智慧股票聊天助手啟動中...")

    # 初始化資料庫
    await database.init_db()

    # 清理過期對話紀錄
    settings = get_settings()
    cleaned = await database.cleanup_expired(settings.conversation_expire_days)
    if cleaned > 0:
        logger.info("已清理 %d 筆過期對話紀錄", cleaned)

    logger.info("✅ 服務已就緒")

    yield

    # 關閉
    logger.info("👋 服務關閉中...")


# 建立 FastAPI 應用程式
app = FastAPI(
    title="LINE Bot 智慧股票聊天助手",
    description="整合 Gemini AI 與台股即時報價的 LINE Bot",
    version="1.1.0",
    lifespan=lifespan,
)

# 註冊路由
app.include_router(webhook_router)


@app.get("/health")
async def health_check():
    """健康檢查端點（部署平台用）"""
    return {"status": "ok", "service": "line-bot-stock"}
