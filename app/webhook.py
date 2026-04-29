"""LINE Webhook Handler

接收 LINE Webhook POST、驗證簽章、解析事件。
立即回傳 HTTP 200，以 asyncio.create_task() 非同步處理訊息。
"""

import asyncio
import logging
import traceback

from fastapi import APIRouter, Header, HTTPException, Request

from linebot.v3.webhook import WebhookParser
from linebot.v3.webhooks import (
    FollowEvent,
    MessageEvent,
    TextMessageContent,
)
from linebot.v3.exceptions import InvalidSignatureError

from app.config import get_settings
from app.router import route_message
from app.services.line_reply import reply_text
from app.utils.formatters import format_welcome_message, format_unsupported_message

logger = logging.getLogger(__name__)

webhook_router = APIRouter()

# 延遲初始化的 parser
_parser: WebhookParser | None = None


def _get_parser() -> WebhookParser:
    """取得 WebhookParser 實例（延遲初始化）"""
    global _parser
    if _parser is None:
        settings = get_settings()
        _parser = WebhookParser(settings.line_channel_secret)
    return _parser


async def _handle_message_event(event: MessageEvent) -> None:
    """處理文字訊息事件"""
    try:
        if not isinstance(event.message, TextMessageContent):
            # 非文字訊息
            await reply_text(event.reply_token, format_unsupported_message())
            return

        user_id = event.source.user_id
        text = event.message.text

        logger.info("收到訊息：user_id=%s, text=%s", user_id, text[:50])

        response = await route_message(user_id, text)
        await reply_text(event.reply_token, response)

    except Exception as e:
        logger.error("處理訊息失敗：%s\n%s", str(e), traceback.format_exc())
        try:
            await reply_text(event.reply_token, "系統忙碌中，請稍後再試 ⏳")
        except Exception:
            logger.error("降級回覆也失敗了")


async def _handle_follow_event(event: FollowEvent) -> None:
    """處理加入好友事件：發送歡迎訊息"""
    try:
        logger.info("新好友加入：user_id=%s", event.source.user_id)
        await reply_text(event.reply_token, format_welcome_message())
    except Exception as e:
        logger.error("處理 Follow 事件失敗：%s", str(e))


async def _safe_task(coro) -> None:
    """安全執行非同步任務，確保例外被記錄"""
    try:
        await coro
    except Exception as e:
        logger.error("背景任務失敗：%s\n%s", str(e), traceback.format_exc())


@webhook_router.post("/callback")
async def callback(
    request: Request,
    x_line_signature: str = Header(...),
) -> str:
    """LINE Webhook 接收端點

    驗證簽章後立即回傳 HTTP 200，
    以 asyncio.create_task() 非同步處理訊息。
    """
    body = await request.body()
    body_text = body.decode("utf-8")

    logger.info("收到 Webhook 請求，body 長度=%d", len(body_text))

    # 驗證簽章
    parser = _get_parser()
    try:
        events = parser.parse(body_text, x_line_signature)
    except InvalidSignatureError:
        logger.warning("簽章驗證失敗")
        raise HTTPException(status_code=400, detail="Invalid signature")

    logger.info("解析到 %d 個事件", len(events))

    # 非同步處理每個事件
    for event in events:
        logger.info("事件類型：%s", type(event).__name__)
        if isinstance(event, MessageEvent):
            asyncio.create_task(_safe_task(_handle_message_event(event)))
        elif isinstance(event, FollowEvent):
            asyncio.create_task(_safe_task(_handle_follow_event(event)))
        else:
            logger.info("未處理的事件類型：%s", type(event).__name__)

    return "OK"
