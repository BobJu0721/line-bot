"""應用程式設定模組

透過 pydantic-settings 從環境變數載入設定，
提供型別安全與自動驗證。
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """應用程式設定，從 .env 檔案或環境變數載入"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LINE Bot
    line_channel_secret: str
    line_channel_access_token: str

    # Google Gemini AI
    gemini_api_key: str

    # 對話設定
    context_window_size: int = 10
    conversation_expire_days: int = 30

    # 資料庫
    database_path: str = "data/conversations.db"

    @property
    def database_abs_path(self) -> Path:
        """取得資料庫的絕對路徑"""
        return Path(self.database_path).resolve()


# 全域設定實例（延遲初始化）
_settings: Settings | None = None


def get_settings() -> Settings:
    """取得設定單例"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
