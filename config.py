import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Config:
    # Telegram
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    ADMIN_IDS: list = field(default_factory=lambda: os.getenv("ADMIN_IDS", "").split(",") if os.getenv("ADMIN_IDS") else [])
    
    # DeepSeek
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    
    # Avito
    AVITO_CLIENT_ID: str = os.getenv("AVITO_CLIENT_ID", "")
    AVITO_CLIENT_SECRET: str = os.getenv("AVITO_CLIENT_SECRET", "")
    AVITO_USER_ID: int = field(default_factory=lambda: int(os.getenv("AVITO_USER_ID", "0")))
    
    # Database
    DATABASE_URL: str = field(default_factory=lambda: f"sqlite:///{os.getenv('DB_NAME', 'avito_bot.db')}")
    
    # Продавец по умолчанию
    DEFAULT_CITY: str = os.getenv("DEFAULT_CITY", "Москва")
    DEFAULT_MEETING_POINT: str = os.getenv("DEFAULT_MEETING_POINT", "м. Пушкинская")
    DEFAULT_PHONE: str = os.getenv("DEFAULT_PHONE", "")
    WORK_HOURS_START: int = field(default_factory=lambda: int(os.getenv("WORK_HOURS_START", "10")))
    WORK_HOURS_END: int = field(default_factory=lambda: int(os.getenv("WORK_HOURS_END", "20")))

config = Config()