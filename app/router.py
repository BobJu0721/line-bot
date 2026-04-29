"""訊息意圖路由模組

解析使用者訊息，判斷意圖並路由至對應的 Service 處理。
"""

import logging
import re

from app import database
from app.services import ai_chat, stock
from app.utils.formatters import (
    format_help_message,
    format_reset_empty,
    format_reset_success,
)

logger = logging.getLogger(__name__)

# 股價查詢正則：匹配「股價 2330」、「查詢 台積電」、「stock TSMC」
STOCK_PATTERN = re.compile(r"^(股價|查詢|stock)\s+(.+)$", re.IGNORECASE)

# 幫助指令
HELP_PATTERN = re.compile(r"^(幫助|help|/help)$", re.IGNORECASE)

# 清除對話指令
RESET_PATTERN = re.compile(r"^(清除對話|重置|/reset)$", re.IGNORECASE)


async def route_message(user_id: str, text: str) -> str:
    """路由使用者訊息至對應的處理邏輯

    Args:
        user_id: LINE 使用者 ID
        text: 使用者發送的文字訊息

    Returns:
        要回覆給使用者的文字內容
    """
    text = text.strip()

    # 1. 檢查是否為幫助指令
    if HELP_PATTERN.match(text):
        logger.info("路由：幫助指令 (user_id=%s)", user_id)
        return format_help_message()

    # 2. 檢查是否為清除對話指令
    if RESET_PATTERN.match(text):
        logger.info("路由：清除對話 (user_id=%s)", user_id)
        deleted = await database.delete_history(user_id)
        if deleted > 0:
            return format_reset_success()
        else:
            return format_reset_empty()

    # 3. 檢查是否為股價查詢指令
    stock_match = STOCK_PATTERN.match(text)
    if stock_match:
        query = stock_match.group(2).strip()
        logger.info("路由：股價查詢 (user_id=%s, query=%s)", user_id, query)
        return await stock.query_stock(query)

    # 4. 其餘文字 → AI 聊天
    logger.info("路由：AI 聊天 (user_id=%s)", user_id)
    return await ai_chat.chat(user_id, text)
