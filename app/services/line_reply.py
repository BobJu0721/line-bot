"""LINE 回覆封裝模組

封裝 LINE Messaging API 的回覆邏輯，
提供簡潔的 async 介面供其他模組使用。
"""

import logging

from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
)

from app.config import get_settings

logger = logging.getLogger(__name__)

# 延遲初始化的 API 客戶端
_api_client: ApiClient | None = None
_messaging_api: MessagingApi | None = None


def _get_messaging_api() -> MessagingApi:
    """取得 LINE Messaging API 實例（延遲初始化）"""
    global _api_client, _messaging_api
    if _messaging_api is None:
        settings = get_settings()
        configuration = Configuration(
            access_token=settings.line_channel_access_token
        )
        _api_client = ApiClient(configuration)
        _messaging_api = MessagingApi(_api_client)
    return _messaging_api


async def reply_text(reply_token: str, text: str) -> None:
    """回覆文字訊息給使用者

    Args:
        reply_token: LINE 回覆 token
        text: 要回覆的文字內容
    """
    try:
        api = _get_messaging_api()
        api.reply_message(
            ReplyMessageRequest(
                reply_token=reply_token,
                messages=[TextMessage(text=text)],
            )
        )
        logger.debug("已回覆訊息：token=%s", reply_token[:10])
    except Exception:
        logger.exception("LINE 回覆訊息失敗：token=%s", reply_token[:10])
