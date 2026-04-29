"""Gemini AI 聊天 Service

管理每位使用者的對話上下文，透過 Database 模組持久化。
呼叫 Google Gemini 2.0 Flash API 產生回覆。
"""

import asyncio
import logging

from google import genai
from google.genai.types import Content, Part

from app.config import get_settings
from app import database

logger = logging.getLogger(__name__)

# Gemini 客戶端（延遲初始化）
_client: genai.Client | None = None

# System Prompt 定義 Bot 的角色與行為
SYSTEM_PROMPT = """你是一個智慧股票聊天助手，部署在 LINE 平台上。

你的職責：
1. 以繁體中文回覆使用者的問題
2. 提供股市相關的資訊與分析觀點
3. 回答一般性的聊天問題
4. 保持友善、專業的對話風格

重要規則：
- 所有投資相關的回覆都必須加上免責聲明：「以上僅供參考，不構成投資建議。」
- 回覆內容盡量精簡，適合手機閱讀
- 不要使用 Markdown 格式（LINE 不支援）
- 使用 emoji 讓對話更生動
"""


def _get_client() -> genai.Client:
    """取得 Gemini 客戶端（延遲初始化）"""
    global _client
    if _client is None:
        settings = get_settings()
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _build_contents(history: list[dict], user_message: str) -> list[Content]:
    """將對話歷史與當前訊息組裝為 Gemini API 的 contents 格式

    Args:
        history: 歷史對話紀錄列表
        user_message: 當前使用者訊息

    Returns:
        Gemini API 所需的 Content 列表
    """
    contents: list[Content] = []

    for record in history:
        contents.append(
            Content(
                role=record["role"],
                parts=[Part(text=record["content"])],
            )
        )

    # 加入當前使用者訊息
    contents.append(
        Content(
            role="user",
            parts=[Part(text=user_message)],
        )
    )

    return contents


async def chat(user_id: str, message: str) -> str:
    """處理使用者的聊天訊息

    1. 從 SQLite 取得對話歷史
    2. 組裝 prompt 送往 Gemini API
    3. 將使用者訊息與 AI 回覆存入 SQLite

    Args:
        user_id: LINE 使用者 ID
        message: 使用者的訊息內容

    Returns:
        AI 回覆的文字內容
    """
    settings = get_settings()

    try:
        # 1. 取得歷史對話紀錄
        history = await database.get_history(
            user_id, limit=settings.context_window_size
        )

        # 2. 組裝 contents
        contents = _build_contents(history, message)

        # 3. 呼叫 Gemini API（設定 10 秒 timeout）
        client = _get_client()
        response = await asyncio.wait_for(
            asyncio.to_thread(
                client.models.generate_content,
                model="gemini-3.1-flash-lite-preview",
                contents=contents,
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": 0.7,
                    "max_output_tokens": 500,
                },
            ),
            timeout=30.0,
        )

        ai_reply = response.text or "抱歉，我無法產生回覆。"

        # 4. 儲存使用者訊息與 AI 回覆至 SQLite
        await database.save_message(user_id, "user", message)
        await database.save_message(user_id, "model", ai_reply)

        logger.info(
            "AI 聊天完成：user_id=%s, prompt_len=%d, reply_len=%d",
            user_id,
            len(message),
            len(ai_reply),
        )

        return ai_reply

    except asyncio.TimeoutError:
        logger.warning("Gemini API 逾時：user_id=%s", user_id)
        return "AI 暫時無法回應，請稍後再試 ⏳"

    except Exception as e:
        import traceback
        logger.error("Gemini API 呼叫失敗：user_id=%s\n%s", user_id, traceback.format_exc())
        return "AI 暫時無法回應，請稍後再試 ⏳"
