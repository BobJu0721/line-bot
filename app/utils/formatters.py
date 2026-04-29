"""訊息格式化工具

提供股價查詢、歡迎訊息、幫助訊息等的格式化模板。
"""


def format_stock_price(
    code: str,
    name: str,
    price: float,
    change: float,
    change_percent: float,
    volume: int,
    timestamp: str,
    is_realtime: bool = True,
) -> str:
    """格式化股價查詢回覆訊息

    Args:
        code: 股票代號
        name: 股票名稱
        price: 成交價
        change: 漲跌金額
        change_percent: 漲跌百分比
        volume: 成交量（張）
        timestamp: 更新時間
        is_realtime: 是否為即時報價

    Returns:
        格式化後的股價訊息字串
    """
    # 漲跌符號
    if change > 0:
        arrow = "▲"
        sign = "+"
    elif change < 0:
        arrow = "▼"
        sign = ""
    else:
        arrow = "─"
        sign = ""

    lines = [
        f"📈 {name}（{code}）",
        "━━━━━━━━━━━━━━",
        f"💰 成交價：${price:,.2f}",
        f"📊 漲跌：{arrow} {sign}{change:,.2f}（{sign}{change_percent:,.2f}%）",
        f"📦 成交量：{volume:,} 張",
        f"🕐 更新時間：{timestamp}",
    ]

    if not is_realtime:
        lines.append("")
        lines.append("ℹ️ 目前非交易時段，顯示最近收盤資訊。")

    lines.append("")
    lines.append("⚠️ 資料僅供參考，不構成投資建議。")

    return "\n".join(lines)


def format_welcome_message() -> str:
    """格式化歡迎訊息"""
    return (
        "👋 嗨！我是你的智慧股票助手 🤖\n"
        "\n"
        "我可以幫你：\n"
        "📈 查詢股價 — 輸入「股價 2330」或「股價 台積電」\n"
        "💬 聊天問答 — 直接輸入任何問題\n"
        "🗑️ 清除對話 — 輸入「清除對話」重新開始\n"
        "\n"
        "輸入「幫助」查看更多指令 ✨"
    )


def format_help_message() -> str:
    """格式化幫助訊息"""
    return (
        "📖 使用說明\n"
        "━━━━━━━━━━━━━━\n"
        "\n"
        "📈 查詢股價：\n"
        "  • 股價 2330\n"
        "  • 查詢 台積電\n"
        "  • stock 2330\n"
        "\n"
        "💬 AI 聊天：\n"
        "  • 直接輸入任何問題即可\n"
        "  • 我會記住對話上下文\n"
        "\n"
        "🗑️ 清除對話紀錄：\n"
        "  • 清除對話\n"
        "  • 重置\n"
        "  • /reset\n"
        "\n"
        "❓ 查看此說明：\n"
        "  • 幫助\n"
        "  • help\n"
        "  • /help\n"
        "\n"
        "⚠️ 投資相關回覆僅供參考，不構成投資建議。"
    )


def format_reset_success() -> str:
    """格式化清除對話成功訊息"""
    return "🗑️ 已清除你的所有對話紀錄！\n現在可以重新開始全新的對話 ✨"


def format_reset_empty() -> str:
    """格式化無紀錄需要清除的訊息"""
    return "目前沒有對話紀錄需要清除喔 📭"


def format_error_generic() -> str:
    """格式化一般性錯誤訊息"""
    return "系統忙碌中，請稍後再試 ⏳"


def format_error_ai() -> str:
    """格式化 AI 無法回應的錯誤訊息"""
    return "AI 暫時無法回應，請稍後再試 ⏳"


def format_error_stock_not_found() -> str:
    """格式化查無股票的錯誤訊息"""
    return "找不到這檔股票，請確認代號或名稱是否正確 🔍"


def format_unsupported_message() -> str:
    """格式化不支援的訊息類型"""
    return "目前僅支援文字訊息喔 📝"
