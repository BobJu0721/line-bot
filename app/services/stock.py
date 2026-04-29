"""股價查詢 Service

查詢台灣上市櫃股票即時報價。
使用 twstock 套件，資料來源為證交所公開資料。
"""

import logging
from datetime import datetime

import twstock

from app.utils.formatters import format_stock_price, format_error_stock_not_found

logger = logging.getLogger(__name__)

# 建立名稱到代號的反查字典（延遲初始化）
_name_to_code: dict[str, str] | None = None


def _get_name_to_code() -> dict[str, str]:
    """取得股票名稱到代號的對照表（延遲初始化）"""
    global _name_to_code
    if _name_to_code is None:
        _name_to_code = {}
        for code, stock_info in twstock.codes.items():
            if stock_info.name:
                _name_to_code[stock_info.name] = code
    return _name_to_code


def _resolve_stock_code(query: str) -> str | None:
    """解析股票代號或名稱，回傳代號

    Args:
        query: 使用者輸入的代號或名稱

    Returns:
        股票代號，若查無則回傳 None
    """
    query = query.strip()

    # 如果是純數字，視為代號
    if query.isdigit() and query in twstock.codes:
        return query

    # 嘗試以名稱反查代號
    name_map = _get_name_to_code()
    if query in name_map:
        return name_map[query]

    # 嘗試模糊匹配（代號可能帶有字母，如 ETF）
    if query.upper() in twstock.codes:
        return query.upper()

    return None


async def query_stock(query: str) -> str:
    """查詢股票即時報價

    Args:
        query: 股票代號或名稱

    Returns:
        格式化後的股價訊息或錯誤提示
    """
    try:
        # 解析代號
        code = _resolve_stock_code(query)
        if code is None:
            return format_error_stock_not_found()

        # 取得股票名稱
        stock_info = twstock.codes.get(code)
        name = stock_info.name if stock_info else code

        # 取得即時報價
        realtime_data = twstock.realtime.get(code)

        if not realtime_data or not realtime_data.get("success"):
            return format_error_stock_not_found()

        info = realtime_data.get("info", {})
        real_price = realtime_data.get("realtime", {})

        # 解析價格資訊
        latest_price = float(real_price.get("latest_trade_price", 0) or 0)
        open_price = float(real_price.get("open", 0) or 0)
        yesterday_close = float(info.get("lastTradingPrice", 0) or 0)

        # 計算漲跌
        if yesterday_close > 0:
            change = latest_price - yesterday_close
            change_percent = (change / yesterday_close) * 100
        else:
            change = 0.0
            change_percent = 0.0

        # 成交量
        accumulate_volume = int(real_price.get("accumulate_trade_volume", 0) or 0)

        # 時間
        timestamp = datetime.now().strftime("%Y/%m/%d %H:%M")

        # 判斷是否為即時報價（簡單判斷：有最新成交價且不為 0）
        is_realtime = latest_price > 0

        if not is_realtime:
            # 非交易時段，使用昨日收盤價
            latest_price = yesterday_close
            change = 0.0
            change_percent = 0.0

        logger.info("股價查詢成功：code=%s, price=%.2f", code, latest_price)

        return format_stock_price(
            code=code,
            name=name,
            price=latest_price,
            change=change,
            change_percent=change_percent,
            volume=accumulate_volume,
            timestamp=timestamp,
            is_realtime=is_realtime,
        )

    except Exception:
        logger.exception("股價查詢失敗：query=%s", query)
        return "股價查詢發生錯誤，請稍後再試 ⏳"
